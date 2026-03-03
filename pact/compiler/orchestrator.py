"""Orchestrator — the main compilation pipeline.

Parse → Validate → AI Generate → Emit → Verify → Build App.
This is the heart of `pact compile`.
"""
import builtins
_orig_print = builtins.print
def print(*args, **kwargs):
    kwargs.setdefault('flush', True)
    _orig_print(*args, **kwargs)

import os
import json
import time
from pathlib import Path
from pact.parser import parse_pact_file
from pact.parser.ast_nodes import PactFile
from pact.compiler.ai_bridge import generate_implementation
from pact.compiler.emitters.pydantic_emitter import emit_pydantic_models
from pact.compiler.emitters.implementation_emitter import emit_implementation
from pact.compiler.emitters.pytest_emitter import emit_pytest_suite
from pact.runtime.verifier import verify_intent, format_report


class CompileResult:
    def __init__(self):
        self.success = False
        self.output_dir = ""
        self.app_dir = ""
        self.files_generated = []
        self.generation_meta = {}
        self.verification_report = None
        self.errors = []


def compile_pact(pact_path: str, output_dir: str = None, api_key: str = None,
                 auto_verify: bool = True, build_app: bool = True) -> CompileResult:
    """Full compilation pipeline for a .pact file.

    1. Parse the .pact file into an AST
    2. Generate Pydantic models from types
    3. Call Claude API to generate implementation
    4. Generate pytest suite from guarantees
    5. Verify all guarantees pass
    6. Generate complete web application
    """
    result = CompileResult()

    try:
        # 1. Parse
        total_steps = 6 if build_app else 5
        print(f"  [1/{total_steps}] Parsing .pact file...")
        pact = parse_pact_file(pact_path)
        print(f"        Parsed: {pact.meta.name} v{pact.meta.version}")
        print(f"        Intents: {[i.name for i in pact.intents]}")
        print(f"        Types: {[t.name for t in pact.types]}")

        # Setup output directory
        if output_dir is None:
            output_dir = str(Path(pact_path).parent / ".pact_build")
        os.makedirs(output_dir, exist_ok=True)
        result.output_dir = output_dir

        # 2. Generate Pydantic models
        print(f"\n  [2/{total_steps}] Generating Pydantic models from types...")
        models_code = emit_pydantic_models(pact)
        models_path = Path(output_dir) / f"{pact.meta.name}_models.py"
        models_path.write_text(models_code)
        result.files_generated.append(str(models_path))
        print(f"        Generated: {models_path.name}")

        # Track impl code for app generation
        impl_code_map = {}

        # 3. Generate implementations for each intent
        for intent in pact.intents:
            print(f"\n  [3/{total_steps}] Generating implementation for intent '{intent.name}'...")
            print(f"        Calling Claude API (this may take a moment)...")

            gen_result = generate_implementation(pact, intent, api_key=api_key)
            result.generation_meta = gen_result

            impl_code = emit_implementation(pact, intent, gen_result["code"], gen_result)
            impl_code_map[intent.name] = impl_code
            impl_path = Path(output_dir) / f"{intent.name}_impl.py"
            impl_path.write_text(impl_code)
            result.files_generated.append(str(impl_path))
            print(f"        Generated: {impl_path.name}")
            print(f"        Generation ID: {gen_result['generation_id']}")

            if gen_result.get("reasoning"):
                print(f"        AI reasoning: {gen_result['reasoning'][:100]}...")

            # 4. Generate test suite
            print(f"\n  [4/{total_steps}] Generating guarantee tests for '{intent.name}'...")
            test_code = emit_pytest_suite(pact, intent)
            test_path = Path(output_dir) / f"{intent.name}_test.py"
            test_path.write_text(test_code)
            result.files_generated.append(str(test_path))
            print(f"        Generated: {test_path.name}")
            print(f"        Guarantees: {len(intent.guarantees)}")

        # 5. Write metadata
        meta_path = Path(output_dir) / f"{pact.meta.name}.pact.lock"
        app_folder_name = f"{pact.meta.name}_app"
        expected_app_dir = str(Path(pact_path).parent / app_folder_name)
        lock_data = {
            "pact_name": pact.meta.name,
            "pact_version": pact.meta.version,
            "source": pact_path,
            "compiled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "generation_id": result.generation_meta.get("generation_id", ""),
            "model": result.generation_meta.get("model", ""),
            "files": result.files_generated,
            "app_dir": expected_app_dir,
        }
        meta_path.write_text(json.dumps(lock_data, indent=2))
        result.files_generated.append(str(meta_path))

        # Write explain file
        if result.generation_meta.get("reasoning"):
            explain_path = Path(output_dir) / f"{pact.meta.name}.pact.explain"
            explain_data = {
                "intent": pact.intents[0].name if pact.intents else "",
                "reasoning": result.generation_meta.get("reasoning", ""),
                "generation_id": result.generation_meta.get("generation_id", ""),
            }
            explain_path.write_text(json.dumps(explain_data, indent=2))
            result.files_generated.append(str(explain_path))

        # 5. Auto-verify if requested
        if auto_verify and pact.intents:
            print(f"\n  [5/{total_steps}] Verifying guarantees...")
            for intent in pact.intents:
                report = verify_intent(output_dir, intent.name, pact_path)
                result.verification_report = report
                print(format_report(report))

        verification_passed = (
            result.verification_report is None
            or result.verification_report.all_passed
        )

        # 6. Generate complete web application
        if build_app and verification_passed and pact.intents:
            print(f"\n  [6/{total_steps}] Generating complete web application...")

            from pact.compiler.emitters.app_emitter import emit_app

            # App goes in a folder next to the .pact file
            pact_dir = Path(pact_path).parent
            app_folder_name = f"{pact.meta.name}_app"
            app_dir = str(pact_dir / app_folder_name)

            for intent in pact.intents:
                impl_code = impl_code_map.get(intent.name, "")
                print(f"        Building app for intent '{intent.name}'...")
                print(f"        Calling Claude API for UI generation...")

                app_result = emit_app(
                    pact, intent, impl_code,
                    app_dir=app_dir,
                    api_key=api_key,
                )
                result.app_dir = app_result["app_dir"]
                result.files_generated.extend(app_result["files"])
                print(f"        App generated: {app_dir}/")
                print(f"        Files: {len(app_result['files'])}")

        elif build_app and not verification_passed:
            print(f"\n  [6/{total_steps}] Skipping app generation — guarantees failed.")
            print(f"        Fix the .pact file and recompile.")

        result.success = verification_passed

    except Exception as e:
        result.errors.append(str(e))
        print(f"\n  ERROR: {e}")

    return result
