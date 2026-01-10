#!/usr/bin/env python3
"""
LED Color Conversion Script

Converts green LED pulse datasets to red or blue variants by manipulating
ROI pixels in video frame sequences.

Usage:
    python convert_led_colors.py -d <dataset_folder> -r  # Convert to red
    python convert_led_colors.py -d <dataset_folder> -b  # Convert to blue
    python convert_led_colors.py -d <dataset_folder> -r -b  # Both variants
"""

import argparse
import json
import shutil
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import sys

try:
    from PIL import Image
    import numpy as np
except ImportError:
    print("Error: Required dependencies not installed.")
    print("Please install: pip install pillow numpy")
    sys.exit(1)


class LEDColorConverter:
    """Converts LED colors in video frame datasets."""

    def __init__(self, dataset_path: Path):
        self.dataset_path = dataset_path
        self.meta_file = None
        self.metadata = None

    def find_metadata_file(self) -> Optional[Path]:
        """Find the .meta JSON file in the dataset directory."""
        meta_files = list(self.dataset_path.glob("*.meta"))

        if not meta_files:
            # Also try .json extension
            meta_files = list(self.dataset_path.glob("*.json"))

        if not meta_files:
            print(f"Error: No .meta or .json file found in {self.dataset_path}")
            return None

        if len(meta_files) > 1:
            print(f"Warning: Multiple metadata files found, using {meta_files[0]}")

        return meta_files[0]

    def load_metadata(self) -> bool:
        """Load and parse the metadata file."""
        self.meta_file = self.find_metadata_file()
        if not self.meta_file:
            return False

        try:
            with open(self.meta_file, 'r') as f:
                self.metadata = json.load(f)
            print(f"Loaded metadata from: {self.meta_file.name}")
            return True
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON metadata: {e}")
            return False

    def get_roi_coords(self) -> Optional[Tuple[int, int, int, int]]:
        """Extract ROI coordinates from metadata.

        Returns: (x, y, width, height) or None if not found
        """
        # Try different common metadata structures
        if isinstance(self.metadata, dict):
            # Try direct ROI field
            if 'roi' in self.metadata:
                roi = self.metadata['roi']
                if isinstance(roi, dict):
                    return (
                        roi.get('x', 0),
                        roi.get('y', 0),
                        roi.get('width', roi.get('w', 0)),
                        roi.get('height', roi.get('h', 0))
                    )
                elif isinstance(roi, list) and len(roi) >= 4:
                    return tuple(roi[:4])

            # Try bounding box
            if 'bbox' in self.metadata:
                bbox = self.metadata['bbox']
                if isinstance(bbox, list) and len(bbox) >= 4:
                    return tuple(bbox[:4])

        # If ROI not found in metadata, return None
        # We'll prompt user or use full image
        return None

    def convert_green_to_target(
        self,
        image: Image.Image,
        roi: Optional[Tuple[int, int, int, int]],
        target_color: str
    ) -> Image.Image:
        """Convert green pixels in ROI to target color.

        Args:
            image: PIL Image object
            roi: (x, y, width, height) or None for full image
            target_color: 'red' or 'blue'

        Returns:
            Modified PIL Image
        """
        # Convert to numpy array for easier manipulation
        img_array = np.array(image)

        # Define ROI boundaries
        if roi:
            x, y, w, h = roi
            roi_slice = img_array[y:y+h, x:x+w]
        else:
            # Use entire image
            roi_slice = img_array
            x, y = 0, 0

        # Create a copy to modify
        modified_roi = roi_slice.copy()

        # Extract RGB channels
        r = modified_roi[:, :, 0].astype(float)
        g = modified_roi[:, :, 1].astype(float)
        b = modified_roi[:, :, 2].astype(float)

        # Identify green-dominant pixels
        # Green LED typically has: G > R and G > B
        green_mask = (g > r) & (g > b) & (g > 50)  # Threshold to avoid noise

        if target_color == 'red':
            # Transfer green intensity to red channel
            modified_roi[:, :, 0][green_mask] = g[green_mask]  # R = G
            modified_roi[:, :, 1][green_mask] = r[green_mask]  # G = R (dimmed)
            modified_roi[:, :, 2][green_mask] = b[green_mask]  # B stays low

        elif target_color == 'blue':
            # Transfer green intensity to blue channel
            modified_roi[:, :, 0][green_mask] = r[green_mask]  # R stays low
            modified_roi[:, :, 1][green_mask] = r[green_mask]  # G = R (dimmed)
            modified_roi[:, :, 2][green_mask] = g[green_mask]  # B = G

        # Put modified ROI back into image
        if roi:
            img_array[y:y+h, x:x+w] = modified_roi
        else:
            img_array = modified_roi

        return Image.fromarray(img_array)

    def process_dataset(self, target_color: str) -> bool:
        """Process entire dataset for a target color.

        Args:
            target_color: 'red' or 'blue'

        Returns:
            True if successful
        """
        # Create output directory
        output_dir = self.dataset_path.parent / f"{self.dataset_path.name}_{target_color}"
        output_dir.mkdir(exist_ok=True)
        print(f"\nCreating {target_color} variant in: {output_dir}")

        # Get ROI coordinates
        roi = self.get_roi_coords()
        if roi:
            print(f"Using ROI: x={roi[0]}, y={roi[1]}, w={roi[2]}, h={roi[3]}")
        else:
            print("Warning: No ROI found in metadata, processing entire image")
            user_input = input("Continue? (y/n): ").lower()
            if user_input != 'y':
                return False

        # Find all JPG files
        jpg_files = sorted(list(self.dataset_path.glob("*.jpg")) +
                          list(self.dataset_path.glob("*.jpeg")) +
                          list(self.dataset_path.glob("*.JPG")) +
                          list(self.dataset_path.glob("*.JPEG")))

        if not jpg_files:
            print(f"Error: No JPG files found in {self.dataset_path}")
            return False

        print(f"Processing {len(jpg_files)} frames...")

        # Process each frame
        for idx, jpg_file in enumerate(jpg_files, 1):
            try:
                # Load image
                img = Image.open(jpg_file)

                # Convert color
                converted_img = self.convert_green_to_target(img, roi, target_color)

                # Save to output directory
                output_path = output_dir / jpg_file.name
                converted_img.save(output_path, quality=95)

                # Progress indicator
                if idx % 10 == 0 or idx == len(jpg_files):
                    print(f"  Processed {idx}/{len(jpg_files)} frames", end='\r')

            except Exception as e:
                print(f"\nError processing {jpg_file.name}: {e}")
                continue

        print(f"\n  Completed {len(jpg_files)} frames")

        # Copy metadata file to output directory
        if self.meta_file:
            output_meta = output_dir / self.meta_file.name

            # Update metadata to reflect color change
            updated_metadata = self.metadata.copy()
            if isinstance(updated_metadata, dict):
                updated_metadata['source_dataset'] = str(self.dataset_path.name)
                updated_metadata['led_color'] = target_color
                updated_metadata['generated_by'] = 'convert_led_colors.py'

            with open(output_meta, 'w') as f:
                json.dump(updated_metadata, f, indent=2)

            print(f"  Copied metadata to: {output_meta.name}")

        print(f"✓ {target_color.capitalize()} variant created successfully")
        return True


def main():
    parser = argparse.ArgumentParser(
        description='Convert green LED pulse datasets to red or blue variants'
    )
    parser.add_argument(
        '-d', '--directory',
        type=str,
        required=True,
        help='Path to dataset folder containing JPG frames and .meta file'
    )
    parser.add_argument(
        '-r', '--red',
        action='store_true',
        help='Create red LED variant'
    )
    parser.add_argument(
        '-b', '--blue',
        action='store_true',
        help='Create blue LED variant'
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.red and not args.blue:
        print("Error: Must specify at least one color variant (-r or -b)")
        parser.print_help()
        sys.exit(1)

    dataset_path = Path(args.directory)
    if not dataset_path.exists():
        print(f"Error: Directory not found: {dataset_path}")
        sys.exit(1)

    if not dataset_path.is_dir():
        print(f"Error: Path is not a directory: {dataset_path}")
        sys.exit(1)

    # Initialize converter
    converter = LEDColorConverter(dataset_path)

    # Load metadata
    if not converter.load_metadata():
        sys.exit(1)

    # Process requested color variants
    success = True

    if args.red:
        if not converter.process_dataset('red'):
            success = False

    if args.blue:
        if not converter.process_dataset('blue'):
            success = False

    if success:
        print("\n✓ All conversions completed successfully!")
    else:
        print("\n⚠ Some conversions failed")
        sys.exit(1)


if __name__ == '__main__':
    main()
