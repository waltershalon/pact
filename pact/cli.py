"""Pact CLI — command-line interface for the Pact compiler.

Usage:
    pact setup              Set up your API key (first-time config)
    pact compile <file>     Compile a .pact file (parse → AI generate → verify → build app)
    pact verify <file>      Run guarantee tests on a compiled .pact file
    pact view <file>        View a .pact file in natural language
    pact run <file>         Run the compiled implementation
    pact fix <file>         Fix a specific part of a compiled app
    pact export <file>      Export compiled app as a zip for deployment
"""
import sys
import os
import json
import click
from pathlib import Path


@click.group()
@click.version_option(version="0.3.0", prog_name="pact")
def cli():
    """Pact — Intent-first programming for the AI-collaborative era.

    You don't write code. You write pacts. AI honors them.

    Get started:
        pact setup                          Configure your API key
        pact compile myapp.pact             Build your app
    """
    pass


@cli.command()
def setup():
    """Set up Pact with your AI provider API key.

    Run this once. Your key is saved to ~/.pactrc and used for all future commands.
    """
    from pact.config import load_config, save_config, get_config_path

    click.echo("")
    click.echo("  ╔══════════════════════════════════════╗")
    click.echo("  ║           PACT SETUP                 ║")
    click.echo("  ╚══════════════════════════════════════╝")
    click.echo("")

    existing = load_config()
    if existing.get("api_key"):
        masked = existing["api_key"][:12] + "..." + existing["api_key"][-4:]
        provider = existing.get("api_provider", "anthropic")
        click.echo(f"  Already configured:")
        click.echo(f"    Provider: {provider}")
        click.echo(f"    Key: {masked}")
        click.echo("")
        if not click.confirm("  Reconfigure?", default=False):
            click.echo("  Keeping existing config.")
            return

    click.echo("  Which AI provider do you want to use?")
    click.echo("")
    click.echo("    [1] Anthropic (Claude) — recommended")
    click.echo("        Get a key at: console.anthropic.com")
    click.echo("")
    click.echo("    [2] OpenAI (GPT)")
    click.echo("        Get a key at: platform.openai.com")
    click.echo("")

    choice = click.prompt("  Choose", type=click.IntRange(1, 2), default=1)
    provider = "anthropic" if choice == 1 else "openai"

    click.echo("")
    api_key = click.prompt("  Paste your API key", hide_input=False)

    if not api_key or len(api_key) < 10:
        click.echo("  That doesn't look like a valid API key.")
        sys.exit(1)

    config = {
        "api_provider": provider,
        "api_key": api_key.strip(),
    }
    save_config(config)

    click.echo("")
    click.echo(f"  Saved to {get_config_path()}")
    click.echo("")
    click.echo("  You're ready. Create a .pact file and run:")
    click.echo("    pact compile yourapp.pact")
    click.echo("")


@cli.command()
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output directory for generated files")
@click.option("--api-key", default=None, help="Claude API key (or set ANTHROPIC_API_KEY)")
@click.option("--no-verify", is_flag=True, help="Skip automatic verification after compilation")
@click.option("--no-app", is_flag=True, help="Skip web application generation")
def compile(pact_file, output, api_key, no_verify, no_app):
    """Compile a .pact file — generates implementation, verifies guarantees, builds the app."""
    click.echo("")
    click.echo("  ╔══════════════════════════════════════╗")
    click.echo("  ║          PACT COMPILER v0.2          ║")
    click.echo("  ╚══════════════════════════════════════╝")
    click.echo("")

    from pact.compiler.orchestrator import compile_pact

    result = compile_pact(
        pact_path=pact_file,
        output_dir=output,
        api_key=api_key,
        auto_verify=not no_verify,
        build_app=not no_app,
    )

    if result.success:
        click.echo("")
        click.echo("  ══════════════════════════════════════")
        click.echo("  COMPILATION SUCCESSFUL")
        click.echo(f"  Build: {result.output_dir}")
        if result.app_dir:
            click.echo(f"  App:   {result.app_dir}/")
            click.echo("")
            click.echo("  To run your app:")
            click.echo(f"    cd {result.app_dir}")
            click.echo(f"    pip install -r requirements.txt")
            click.echo(f"    python app.py")
        click.echo(f"  Files generated: {len(result.files_generated)}")
        click.echo("  ══════════════════════════════════════")
    else:
        click.echo("")
        click.echo("  ══════════════════════════════════════")
        click.echo("  COMPILATION COMPLETED WITH ISSUES")
        if result.errors:
            for e in result.errors:
                click.echo(f"  Error: {e}")
        click.echo("  Fix the .pact file and run 'pact compile' again.")
        click.echo("  ══════════════════════════════════════")
        sys.exit(1)


@cli.command()
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Build directory to verify")
def verify(pact_file, output):
    """Run guarantee tests on a previously compiled .pact file."""
    from pact.parser import parse_pact_file
    from pact.runtime.verifier import verify_intent, format_report

    pact = parse_pact_file(pact_file)

    if output is None:
        output = str(Path(pact_file).parent / ".pact_build")

    if not Path(output).exists():
        click.echo(f"  No build found at {output}. Run 'pact compile' first.")
        sys.exit(1)

    click.echo("")
    click.echo("  Verifying guarantees...")

    all_passed = True
    for intent in pact.intents:
        report = verify_intent(output, intent.name, pact_file)
        click.echo(format_report(report))
        if not report.all_passed:
            all_passed = False

    sys.exit(0 if all_passed else 1)


@cli.command()
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--format", "fmt", default="natural", type=click.Choice(["natural"]))
def view(pact_file, fmt):
    """View a .pact file in human-readable format."""
    from pact.parser import parse_pact_file
    from pact.viewer import render_natural_language

    pact = parse_pact_file(pact_file)

    click.echo("")
    if fmt == "natural":
        click.echo(render_natural_language(pact))


@cli.command()
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--input", "-i", "input_file", default=None, help="JSON input file")
@click.option("--output", "-o", default=None, help="Build directory")
def run(pact_file, input_file, output):
    """Run the compiled implementation with input data."""
    from pact.parser import parse_pact_file

    pact = parse_pact_file(pact_file)

    if output is None:
        output = str(Path(pact_file).parent / ".pact_build")

    if not Path(output).exists():
        click.echo(f"  No build found at {output}. Run 'pact compile' first.")
        sys.exit(1)

    # Load input data
    input_data = {}
    if input_file:
        input_data = json.loads(Path(input_file).read_text())
    else:
        # Try reading from stdin
        if not sys.stdin.isatty():
            input_data = json.loads(sys.stdin.read())

    if not input_data:
        click.echo("  No input provided. Use --input <file.json> or pipe JSON to stdin.")
        sys.exit(1)

    # Import and run the implementation
    sys.path.insert(0, output)
    for intent in pact.intents:
        module = __import__(f"{intent.name}_impl")
        func = getattr(module, intent.name)
        result = func(**input_data)

        click.echo("")
        click.echo(f"  Result from '{intent.name}':")
        click.echo(json.dumps(result, indent=2))


@cli.command()
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--instruction", "-i", required=True, help="What to change (natural language)")
@click.option("--file", "-f", "target_file", default=None, help="Which file to fix (auto-detected if not specified)")
@click.option("--api-key", default=None, help="Claude API key (or set ANTHROPIC_API_KEY)")
def fix(pact_file, instruction, target_file, api_key):
    """Fix a specific part of a compiled app without recompiling everything.

    Examples:
        pact fix app.pact -i "make the button green"
        pact fix app.pact -f css -i "add a dark gradient background"
        pact fix app.pact -f app.py -i "add a /health endpoint"
        pact fix app.pact -f impl -i "handle empty input gracefully"
    """
    click.echo("")
    click.echo("  ╔══════════════════════════════════════╗")
    click.echo("  ║            PACT FIX v0.2             ║")
    click.echo("  ╚══════════════════════════════════════╝")
    click.echo("")
    click.echo(f'  Instruction: "{instruction}"')

    from pact.fixer import fix_app

    result = fix_app(
        pact_path=pact_file,
        instruction=instruction,
        target_file=target_file,
        api_key=api_key,
    )

    if result.success:
        click.echo("")
        click.echo("  ══════════════════════════════════════")
        click.echo("  FIX APPLIED SUCCESSFULLY")
        click.echo(f"  File: {result.file_fixed}")
        click.echo("  ══════════════════════════════════════")
    else:
        click.echo("")
        click.echo("  ══════════════════════════════════════")
        click.echo("  FIX COMPLETED WITH ISSUES")
        if result.errors:
            for e in result.errors:
                click.echo(f"  Error: {e}")
        click.echo("  ══════════════════════════════════════")
        sys.exit(1)


@cli.command(name="export")
@click.argument("pact_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output zip file path")
def export_cmd(pact_file, output):
    """Export compiled app as a zip archive for deployment/sharing.

    Anyone who receives the zip can run the app — no Pact needed.
    """
    from pact.exporter import export_app

    click.echo("")
    result = export_app(pact_file, output)

    if result["success"]:
        size_mb = result["size_bytes"] / (1024 * 1024)
        click.echo(f"  Exported: {result['output_path']}")
        click.echo(f"  Size: {size_mb:.1f} MB")
        click.echo("")
        click.echo("  To use: unzip and run `python app.py`")
    else:
        click.echo(f"  Error: {result['error']}")
        sys.exit(1)


def main():
    cli()


if __name__ == "__main__":
    main()
