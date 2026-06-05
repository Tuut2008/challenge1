import argparse
import shutil
import subprocess
from pathlib import Path
import numpy as np

from PIL import Image, ImageFilter

from potrace import Bitmap, POTRACE_TURNPOLICY_MINORITY


def preprocess_image(
    input_path: Path,
    *,
    scale: int,
    threshold: int,
    blur_radius: float,
    close_filter_size: int,
) -> tuple[Image.Image, int, int]:
    # Load image as PIL Image and convert to grayscale
    img_pil = Image.open(input_path).convert("L")
    
    # Get original dimensions from the PIL Image
    original_w, original_h = img_pil.size

    # Apply Median filter if blur_radius > 0 (PIL operation)
    if blur_radius > 0:
        img_pil = img_pil.filter(ImageFilter.MedianFilter(size=3))
        
    # If scaling, resize the PIL Image
    if scale > 1:
        img_pil = img_pil.resize(
            (original_w * scale, original_h * scale),
            Image.Resampling.LANCZOS,
        )
    
    # Convert PIL Image to NumPy array for OpenCV operations
    image_np = np.array(img_pil)
    
    # --- Advanced Binarization (Otsu) ---
    # This automatically finds the best threshold value
    import cv2

    if blur_radius > 0:
        # Swapping Gaussian for Bilateral Filter: 
        # This removes pixel noise/stepping while preserving sharp edges.
        # d=5 or 9 is usually sufficient for icons.
        # To maximize SSIM, we minimize pre-processing blur.
        # If blur_radius is 0, bilateralFilter is effectively skipped.
        if blur_radius > 0:
            image_np = cv2.bilateralFilter(image_np, 5, 50, blur_radius * 5)
    
    _, binary_np = cv2.threshold(image_np, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    # Convert the binary NumPy array back to a PIL Image (mode "1" for binary)
    image_final_pil = Image.fromarray(binary_np).convert("1")

    if close_filter_size > 0:
        size = close_filter_size if close_filter_size % 2 else close_filter_size + 1
        image_final_pil = image_final_pil.filter(ImageFilter.MaxFilter(size))
        image_final_pil = image_final_pil.filter(ImageFilter.MinFilter(size))

    return image_final_pil, original_w, original_h


def point_to_svg(point, scale: int) -> str:
    return f"{point.x / scale:.3f},{point.y / scale:.3f}"


def trace_to_svg(
    image: Image.Image,
    output_path: Path,
    *,
    scale: int,
    original_w: int,
    original_h: int,
    turdsize: int,
    alphamax: float,
    opttolerance: float,
    smooth_iterations: int,
) -> None:
    bitmap = Bitmap(image, blacklevel=0.5)
    path_list = bitmap.trace(
        turdsize=turdsize,
        turnpolicy=POTRACE_TURNPOLICY_MINORITY,
        alphamax=alphamax,
        opticurve=True,
        opttolerance=opttolerance,
        smooth_iterations=smooth_iterations,
    )

    parts = []
    for curve in path_list:
        start = curve.start_point
        if start is None:
            continue

        parts.append(f"M{point_to_svg(start, scale)}")
        for segment in curve.segments:
            if segment.is_corner:
                parts.append(
                    f"L{point_to_svg(segment.c, scale)}"
                    f"L{point_to_svg(segment.end_point, scale)}"
                )
            else:
                parts.append(
                    "C"
                    f"{point_to_svg(segment.c1, scale)} "
                    f"{point_to_svg(segment.c2, scale)} "
                    f"{point_to_svg(segment.end_point, scale)}"
                )
        parts.append("Z")

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{original_w}" height="{original_h}" viewBox="0 0 {original_w} {original_h}">
  <path fill="black" fill-rule="evenodd" d="{' '.join(parts)}"/>
</svg>
'''
    output_path.write_text(svg)


def svg_to_png(svg_path: Path, output_path: Path, width: int, height: int) -> bool:
    magick = shutil.which("magick")
    if magick is None:
        return False

    # Improved rendering: Use white background and flatten to ensure 
    # comparison metrics in evaluate_res.py are accurate
    command = [
        magick, "-background", "white", str(svg_path), 
        "-flatten", "-resize", f"{width}x{height}!", 
        str(output_path)
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr)
        return False
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preprocess a PNG and trace it to a smoother Potrace SVG."
    )
    parser.add_argument("input", nargs="?", default="images", help="Input image file or directory.") # Default to images
    parser.add_argument("-o", "--output", default="results", help="Output directory for results.")
    parser.add_argument("--threshold", type=int, default=128) # Otsu's binarization makes this less critical
    parser.add_argument("--blur", type=float, default=0.0, help="Spatial sigma for bilateral filter (0 to disable)")
    parser.add_argument("--close", type=int, default=0)
    parser.add_argument("--scale", type=int, default=12)
    parser.add_argument("--turdsize", type=int, default=0)
    parser.add_argument("--alphamax", type=float, default=2.0) # Default Potrace value
    parser.add_argument("--smooth", type=int, default=0, help="Iterations of Taubin smoothing (0 to disable)")
    parser.add_argument("--opttolerance", type=float, default=0.001, help="Lower values increase SSIM/fidelity (0.001 for max fidelity)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = Path(args.input)
    output_dir = Path(args.output)
    evaluate_dir = Path("evaluate")

    if not input_path.exists():
        print(f"Error: Input path '{input_path}' does not exist.")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    evaluate_dir.mkdir(parents=True, exist_ok=True)

    # Determine files to process
    if input_path.is_dir():
        valid_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
        files = [f for f in input_path.iterdir() if f.suffix.lower() in valid_extensions]
    else:
        files = [input_path]

    if not files:
        print("No valid images found to process.")
        return

    for img_path in files:
        print(f"Processing: {img_path.name}")
        base_name = img_path.stem
        svg_path = output_dir / f"{base_name}.svg"
        png_path = evaluate_dir / f"{base_name}.png"

        image, original_w, original_h = preprocess_image(
            img_path,
            scale=args.scale,
            threshold=args.threshold,
            blur_radius=args.blur,
            close_filter_size=args.close,
        )

        trace_to_svg(
            image,
            svg_path,
            scale=args.scale,
            original_w=original_w,
            original_h=original_h,
            turdsize=args.turdsize,
            alphamax=args.alphamax,
            smooth_iterations=args.smooth,
            opttolerance=args.opttolerance,
        )

        print(f"  Saved SVG: {svg_path}")

        if svg_to_png(svg_path, png_path, original_w, original_h):
            print(f"  Saved preview PNG: {png_path}")
        else:
            print("  Preview PNG skipped: ImageMagick 'magick' was not found or failed.")


if __name__ == "__main__":
    main()
