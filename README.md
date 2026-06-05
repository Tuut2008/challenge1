# Smooth Potrace Batch Converter & Evaluator

This project is a pure Python port of Peter Selinger's Potrace, enhanced with a batch-processing workflow and an automated evaluation suite. It is designed to convert raster images (PNG, JPG, etc.) into smooth, high-quality SVGs.

## Features

- **Smoothing**: Pre-processes images using Gaussian Blur and Morphological filters to ensure smooth vector paths.
- **Batch Processing**: Convert entire folders of images in one go.
- **Quality Evaluation**: Automatically calculate MSE and PSNR metrics to compare the original image against the generated SVG.
- **Rendering Support**: Uses ImageMagick to dynamically render SVGs for evaluation.

## Prerequisites

- **Python 3.x**
- **ImageMagick**: The `magick` command must be in your system PATH for SVG rendering.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### 1. Batch Convert Images

Place your images in the `images/` folder and run:

```bash
python converter.py
```

- **Output**: SVGs are saved in `results/`, and preview PNGs are saved in `evaluate/`.
- **Customization**: Use `--blur` or `--threshold` to adjust the smoothing quality.

### 2. Evaluate Results

To compare the quality of the generated SVGs against the original images:

```bash
python evaluate_res.py images results
```

This script will:

1. Look for SVGs in `results/`.
2. Automatically render them to temporary PNGs.
3. Output **MSE** (Lower is better) and **PSNR** (Higher is better) for every image.

## Project Structure

- `converter.py`: Main entry point for batch vectorization.
- `evaluate_res.py`: Comprehensive tool for quality metrics.
- `potrace/`: The core vectorization logic (Pure Python).

- `potrace/`: The core vectorization logic (Pure Python).

## Algorithm Overview

The conversion pipeline follows a Potrace-inspired workflow:

- **Preprocessing:** smooth the input with Gaussian blur and morphological filters, convert to grayscale, and threshold to produce a binary bitmap.
- **Path tracing:** detect connected components and trace boundary pixels to form polygonal chains (Potrace-style tracing).
- **Curve fitting:** approximate polygonal chains with smooth Bézier curves, applying corner detection and curve simplification to keep paths compact and faithful.
- **Post-processing & export:** remove small artifacts, optimize path commands, and write SVG output; preview PNGs are rendered (via ImageMagick) for evaluation.

## License

This program is free software; you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation; either version 2, or (at your option) any later version.

# Parallel Projects

This project intentionally duplicates a considerable amount of the API of `pypotrace` such that this library can be used as a drop-in replacement.

To permit performing potrace commands from the commandline, this library offers CLI potrace as an optional package.

# challenge1
