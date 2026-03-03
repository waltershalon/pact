"""Pact Exporter — package compiled apps for deployment/sharing.

    pact export myapp.pact
    → myapp_v1.0.0.zip (just unzip and run `python app.py`)
"""
import json
import shutil
from pathlib import Path
from pact.parser import parse_pact_file


def export_app(pact_path: str, output_path: str = None) -> dict:
    """Export a compiled Pact app as a zip archive.

    Args:
        pact_path: Path to the .pact file
        output_path: Where to save the zip (auto-named if None)

    Returns:
        dict with success, output_path, size_bytes, error
    """
    try:
        pact = parse_pact_file(pact_path)

        # Find the app directory
        pact_dir = Path(pact_path).parent
        app_dir = pact_dir / f"{pact.meta.name}_app"

        if not app_dir.exists():
            return {
                "success": False,
                "error": f"No compiled app found at {app_dir}. Run 'pact compile' first.",
                "output_path": None,
                "size_bytes": 0,
            }

        # Determine output path
        if output_path is None:
            output_path = str(Path.cwd() / f"{pact.meta.name}_v{pact.meta.version}")

        # Remove .zip extension if present (shutil.make_archive adds it)
        if output_path.endswith(".zip"):
            output_path = output_path[:-4]

        # Create the zip
        zip_path = shutil.make_archive(output_path, "zip", root_dir=str(app_dir.parent), base_dir=app_dir.name)

        size = Path(zip_path).stat().st_size

        return {
            "success": True,
            "output_path": zip_path,
            "size_bytes": size,
            "error": None,
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "output_path": None,
            "size_bytes": 0,
        }
