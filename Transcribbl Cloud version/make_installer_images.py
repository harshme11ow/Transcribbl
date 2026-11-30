"""Prepare Inno Setup wizard artwork from the app's Windows icon."""

from pathlib import Path

from PIL import Image


def center_icon(icon, canvas_size, icon_size):
    artwork = icon.resize((icon_size, icon_size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", canvas_size)
    canvas.alpha_composite(
        artwork, ((canvas.width - artwork.width) // 2, (canvas.height - artwork.height) // 2),
    )
    return canvas


def main():
    project = Path(__file__).resolve().parent
    output = project / "build" / "installer"
    output.mkdir(parents=True, exist_ok=True)
    with Image.open(project / "app_icon.ico") as source:
        icon = source.convert("RGBA")
    center_icon(icon, (256, 256), 224).save(output / "wizard_icon.png")
    center_icon(icon, (492, 942), 256).save(output / "wizard_side.png")


if __name__ == "__main__":
    main()
