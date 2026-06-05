import cv2
import numpy as np
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path
from skimage.metrics import structural_similarity as ssim

# ---------- Metrics ----------
def compute_mse(img1, img2):
    return np.mean((img1.astype(float) - img2.astype(float)) ** 2)

def compute_psnr(mse):
    if mse == 0:
        return float("inf")
    return 10 * np.log10((255**2) / mse)

def render_svg_to_temp_png(svg_path: Path, width: int, height: int) -> Path:
    magick = shutil.which("magick")
    if not magick:
        return None
    
    temp_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    temp_path = Path(temp_file.name)
    temp_file.close()
    
    # Render SVG to PNG with white background to match original images
    command = [magick, "-background", "white", str(svg_path), "-flatten", 
               "-resize", f"{width}x{height}!", str(temp_path)]
    try:
        subprocess.run(command, check=True, capture_output=True)
        return temp_path
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        return None

# ---------- Compare ----------
def count_svg_nodes(svg_path: Path) -> int:
    """Counts number of path commands in the SVG to measure complexity."""
    if not svg_path.exists():
        return 0
    content = svg_path.read_text()
    # Very basic count of M, L, C commands
    return sum(content.count(c) for c in ['M', 'L', 'C'])

def evaluate(original_path, reconstructed_path):
    img1 = cv2.imread(original_path)
    img2 = cv2.imread(reconstructed_path)

    img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

    # Convert to grayscale for more robust structural comparison
    # Convert to grayscale for SSIM and structural comparison
    gray1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)

    mse = compute_mse(img1, img2)
    psnr = compute_psnr(mse)
    
    # SSIM returns a value between -1 and 1. 1 is a perfect structural match.
    score, _ = ssim(gray1, gray2, full=True)
    
    # Higher MSE is okay if the path is significantly smoother/simpler
    print(f"  SSIM: {score:.4f} (Perceptual Quality)")
    print(f"  PSNR: {psnr:.2f} dB (Pixel Fidelity)")
    return mse, psnr, score


# ---------- Run ----------
def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate image reconstruction quality.")
    parser.add_argument("original", nargs="?", default="images", help="Folder containing original images.")
    parser.add_argument("evaluated", nargs="?", default="results", help="Folder containing results (PNG or SVG).")
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    original_images_dir = Path(args.original)
    evaluated_pngs_dir = Path(args.evaluated)

    print(f"Evaluating: '{original_images_dir}' vs '{evaluated_pngs_dir}'\n")

    if not original_images_dir.exists():
        print(f"Error: Original images directory '{original_images_dir}' does not exist.")
        exit(1)

    if not evaluated_pngs_dir.exists():
        print(f"Error: Evaluated PNGs directory '{evaluated_pngs_dir}' does not exist.")
        exit(1)

    valid_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
    processed_count = 0
    total_mse = 0
    total_psnr = 0
    total_ssim = 0

    for original_img_path in original_images_dir.iterdir():
        if original_img_path.suffix.lower() in valid_extensions:
            base_name = original_img_path.stem
            
            reconstructed_path = evaluated_pngs_dir / f"{base_name}.png"
            temp_path = None
            
            if not reconstructed_path.exists():
                svg_path = evaluated_pngs_dir / f"{base_name}.svg"
                if svg_path.exists():
                    # Read original to get dimensions for rendering
                    img_orig = cv2.imread(str(original_img_path))
                    if img_orig is not None:
                        h, w = img_orig.shape[:2]
                        temp_path = render_svg_to_temp_png(svg_path, w, h)
                        reconstructed_path = temp_path

            if reconstructed_path and reconstructed_path.exists():
                nodes = count_svg_nodes(evaluated_pngs_dir / f"{base_name}.svg")
                print(f"Evaluating: {original_img_path.name} ({nodes} nodes)")
                mse, psnr, ssim_val = evaluate(str(original_img_path), str(reconstructed_path))
                total_mse += mse
                total_psnr += psnr
                total_ssim += ssim_val
                processed_count += 1
                if temp_path:
                    temp_path.unlink()
            else:
                print(f"Warning: No PNG or SVG found for {original_img_path.name} in {evaluated_pngs_dir}")

    if processed_count == 0:
        print("No images were evaluated.")
    else:
        print(f"\n{'='*30}")
        print(f"AVERAGE MSE:  {total_mse / processed_count:.4f}")
        print(f"AVERAGE PSNR: {total_psnr / processed_count:.2f} dB")
        print(f"AVERAGE SSIM: {total_ssim / processed_count:.4f}")
        print(f"{'='*30}")