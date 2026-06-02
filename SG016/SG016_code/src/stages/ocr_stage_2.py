#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
ocr_stage2.py - ML OCR System Stage 2 (ChatGPT Correction)

Features:
1) Load stage1 results from all folders in GCS bucket
2) Use ChatGPT for context-based text correction
   - Mark uncertain text with [?]
   - Simplify special content tags (formulas, figures, tables, etc.)
   - Only correct special content when high error probability
   - Remove unnecessary content
3) Save corrected results to stage2 folder at the same level as stage1
4) Skip folders that already have stage2 folder
"""
import unicodedata
from urllib.parse import unquote
import os
import re
import json
import logging
import argparse
import difflib
import yaml
from datetime import datetime
from typing import Dict, List, Any, Tuple, Optional, Set

# OpenAI API
from openai import OpenAI

from dotenv import load_dotenv

# Google Cloud Storage
from google.cloud import storage

# ----------------------------
# [1] Config Loader
# ----------------------------
def load_config(config_path="config.yaml"):
    """Load configuration from YAML file. Records config_dir for relative path resolution."""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        config['_config_dir'] = os.path.dirname(os.path.abspath(config_path))
        return config
    except Exception as e:
        print(f"Error loading config file: {e}")
        return None


def _load_prompt(path):
    """Load prompt text from a file. Relative paths resolved against config dir."""
    if not os.path.isabs(path):
        path = os.path.join(config.get('_config_dir', ''), path)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error loading prompt file {path}: {e}")
        raise RuntimeError(f"Failed to load prompt: {path}")


# Load configuration
config = load_config()
if not config:
    raise RuntimeError("Failed to load configuration")

# Load environment variables
load_dotenv(config['env_file_path'])

# Logging configuration
logging.basicConfig(
    level=getattr(logging, config['logging']['level']),
    format=config['logging']['format'],
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Environment variables
BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME", config['gcs']['bucket_name'])
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Initialize OpenAI client
client = None
if OPENAI_API_KEY:
    client = OpenAI(api_key=OPENAI_API_KEY)
    logger.info("OpenAI client initialized successfully")
else:
    logger.warning("OPENAI_API_KEY is not set. ChatGPT calls may fail.")

# Initialize Google Cloud Storage client
try:
    storage_client = storage.Client()
    logger.info("Google Cloud Storage client initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Google Cloud Storage client: {e}")
    storage_client = None

# Special content patterns removed - no longer needed for Stage 1 simplified output

# Simplified tags removed - no longer needed for Stage 1 simplified output

def parse_gcs_prefix(gcs_url: str) -> Tuple[str, str]:
    """
    Separate bucket and prefix parts from gs://bucket/folder/... format
    
    Args:
        gcs_url: GCS URL (gs://bucket/folder/...)
        
    Returns:
        Tuple[str, str]: (bucket_name, prefix)
    """
    no_scheme = gcs_url.replace("gs://", "")
    parts = no_scheme.split("/", 1)
    bucket_name = parts[0]
    prefix = parts[1] if len(parts) > 1 else ""
    return bucket_name, prefix

def load_json_from_gcs(gcs_url: str) -> Optional[Dict]:
    """
    Download JSON file from GCS path and return as Python dict
    
    Args:
        gcs_url: GCS URL (gs://bucket/blob_path)
        
    Returns:
        Optional[Dict]: Loaded JSON data or None (on error)
    """
    try:
        if not gcs_url.startswith("gs://"):
            logger.error(f"Invalid GCS URL format: {gcs_url}")
            return None

        bucket_name, blob_path = parse_gcs_prefix(gcs_url)
        bucket = storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_path)

        if not blob.exists():
            logger.error(f"Blob not found: {gcs_url}")
            return None

        data_str = blob.download_as_text(encoding="utf-8")
        data = json.loads(data_str)
        logger.info(f"JSON loaded successfully: {gcs_url}")
        return data
    except Exception as e:
        logger.error(f"Error loading JSON from GCS: {e}")
        return None

def save_json_to_gcs(data: Dict, gcs_path: str) -> Optional[str]:
    """
    Serialize data to JSON and upload to GCS
    
    Args:
        data: Data to save (dict)
        gcs_path: GCS path (excluding bucket, e.g., "biology/stage2/2010_1_B/page_1_stage2.json")
        
    Returns:
        Optional[str]: Saved GCS URL or None (on error)
    """
    try:
        bucket = storage_client.bucket(BUCKET_NAME)
        if not bucket.exists():
            bucket.create()

        blob = bucket.blob(gcs_path)
        json_data = json.dumps(data, ensure_ascii=False, indent=2)
        blob.upload_from_string(json_data, content_type="application/json")

        logger.info(f"JSON saved successfully: gs://{BUCKET_NAME}/{gcs_path}")
        return f"gs://{BUCKET_NAME}/{gcs_path}"
    except Exception as e:
        logger.error(f"Error saving JSON to GCS: {e}")
        return None

def check_folder_exists(folder_path: str) -> bool:
    """
    Check if GCS folder exists
    
    Args:
        folder_path: GCS folder path (excluding bucket, e.g., "biology/stage2/")
        
    Returns:
        bool: Whether folder exists
    """
    try:
        bucket = storage_client.bucket(BUCKET_NAME)
        # GCS doesn't actually have folder concept, so check if any blob with this prefix exists
        blobs = list(bucket.list_blobs(prefix=folder_path, max_results=1))
        return len(blobs) > 0
    except Exception as e:
        logger.error(f"Error checking if GCS folder exists: {e}")
        return False

# simplify_special_content_tags function removed - no longer needed

# extract_special_content function removed - no longer needed

# restore_special_content function removed - no longer needed

# correct_individual_region function removed - replaced with batch processing

def validate_region_structure(original_regions, processed_regions):
    """
    Validate that processed regions maintain original structure
    
    Args:
        original_regions: Original regions list
        processed_regions: Processed regions list
    
    Returns:
        bool: True if structure is preserved
    """
    if len(original_regions) != len(processed_regions):
        logger.error(f"Region count mismatch: {len(original_regions)} -> {len(processed_regions)}")
        return False
    
    for i, (orig, proc) in enumerate(zip(original_regions, processed_regions)):
        # Check required fields
        if not all(key in proc for key in ["type", "coords", "text"]):
            logger.error(f"Missing required fields in region {i}")
            return False
        
        # Check metadata preservation
        if orig["type"] != proc["type"]:
            logger.error(f"Type mismatch in region {i}: {orig['type']} -> {proc['type']}")
            return False
        
        if orig["coords"] != proc["coords"]:
            logger.error(f"Coords mismatch in region {i}")
            return False
    
    return True

def chatgpt_correct_text(regions_json_str: str) -> Dict[str, Any]:
    """
    Process entire regions JSON at once and return corrected regions in same structure
    
    Args:
        regions_json_str: JSON string of regions array
        
    Returns:
        Dict: Processing results with corrected_regions
    """
    if not client:
        logger.error("OpenAI client not initialized. Check OPENAI_API_KEY.")
        return {"corrected_regions": [], "confidence": 0.0}

    if not regions_json_str:
        return {"corrected_regions": [], "confidence": 0.0}

    try:
        # Parse regions from JSON string
        regions_data = json.loads(regions_json_str)
        if not isinstance(regions_data, list):
            logger.error("Invalid regions data: expected list")
            return {"corrected_regions": [], "confidence": 0.0}
        
        logger.info(f"Processing {len(regions_data)} regions in batch")
        
        # Load system prompt from file (centralized in prompts/)
        system_prompt = _load_prompt(config['stage2']['system_prompt_path'])

        # User prompt with the regions data
        user_prompt = f"Please fix obvious OCR errors in this regions JSON while preserving the exact structure:\n\n{regions_json_str}"
        
        # Call ChatGPT with batch processing
        completion = client.chat.completions.create(
            model=config['stage2']['model'],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_completion_tokens=config['stage2']['max_tokens']
        )
        
        corrected_json_str = completion.choices[0].message.content.strip()
        
        # Remove potential markdown formatting
        if corrected_json_str.startswith("```json"):
            corrected_json_str = corrected_json_str[7:]
        if corrected_json_str.endswith("```"):
            corrected_json_str = corrected_json_str[:-3]
        corrected_json_str = corrected_json_str.strip()
        
        # Parse corrected JSON
        try:
            corrected_regions = json.loads(corrected_json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse ChatGPT response as JSON: {e}")
            logger.warning("Using original regions due to parsing error")
            corrected_regions = regions_data
        
        # Validate structure preservation
        if not validate_region_structure(regions_data, corrected_regions):
            logger.warning("Structure validation failed, using original regions")
            corrected_regions = regions_data
        
        logger.info(f"Successfully processed {len(corrected_regions)} regions in batch")
        
        return {
            "corrected_regions": corrected_regions,
            "confidence": 1.0
        }
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing error: {e}")
        return {"corrected_regions": [], "confidence": 0.0}
    except Exception as e:
        logger.error(f"Error in batch processing: {e}")
        return {"corrected_regions": [], "confidence": 0.0}

def chatgpt_correct_special_content(content_type: str, content: str) -> Dict[str, Any]:
    """
    Use ChatGPT to correct special content (formulas, figures, tables, etc.)
    
    Args:
        content_type: Content type (formula, figure, table, etc.)
        content: Original content
        
    Returns:
        Dict: Correction results (corrected_content, confidence)
    """
    # Return original content without correction
    logger.info(f"{content_type} content is kept as is without correction.")
    return {"corrected_content": content, "confidence": 1.0}

def extract_page_number_from_filename(filename: str) -> Optional[int]:
    """
    Extract page number from filename
    
    Args:
        filename: Filename (e.g., "page_7.json")
        
    Returns:
        Optional[int]: Extracted page number or None
    """
    match = re.search(r'page_(\d+)\.json', filename)
    if match:
        return int(match.group(1))
    return None

def parse_gcs_path(gcs_url: str) -> Tuple[str, str]:
    """
    Parse GCS URL into bucket and path components
    
    Args:
        gcs_url: GCS URL (e.g., gs://bucket/stage_1/subjects/biology)
        
    Returns:
        Tuple[str, str]: (bucket_name, path)
    """
    if not gcs_url.startswith("gs://"):
        raise ValueError("GCS URL must start with gs://")
    
    no_scheme = gcs_url.replace("gs://", "")
    parts = no_scheme.split("/", 1)
    bucket_name = parts[0]
    path = parts[1] if len(parts) > 1 else ""
    return bucket_name, path

def validate_direct_path(gcs_path: str) -> Optional[str]:
    """
    Validate if the given GCS path directly points to a directory with JSON files.
    This function handles Unicode normalization issues (NFC/NFD) for all languages.
    """
    try:
        bucket_name, prefix = parse_gcs_path(gcs_path)
        bucket = storage_client.bucket(bucket_name)

        # 1. URL-decode the prefix first (handles '+' etc.)
        prefix = unquote(prefix)

        # 2. Try with NFC (standard) first
        prefix_nfc = unicodedata.normalize('NFC', prefix)
        logger.info(f"[Validate] Trying NFC (standard) prefix: '{prefix_nfc}'")
        blobs = list(bucket.list_blobs(prefix=prefix_nfc, max_results=config['gcs']['validate_max_results']))

        # 3. If NFC fails, fallback to NFD (for legacy/macOS uploads)
        if not blobs:
            prefix_nfd = unicodedata.normalize('NFD', prefix)
            logger.info(f"[Validate] NFC failed. Trying NFD (legacy) prefix: '{prefix_nfd}'")
            blobs = list(bucket.list_blobs(prefix=prefix_nfd, max_results=config['gcs']['validate_max_results']))

        if not blobs:
            logger.warning(f"[Validate] No blobs found with any normalization form.")
            return None

        # 4. Filter for JSON files
        json_blobs = [b for b in blobs if b.name.endswith('.json')]
        if not json_blobs:
            logger.warning(f"[Validate] Blobs found, but no JSON files.")
            return None

        # 5. Extract the REAL directory path from the first found blob
        first_blob_name = json_blobs[0].name
        directory_parts = first_blob_name.split('/')[:-1]
        actual_directory = '/'.join(directory_parts)
        actual_gcs_path = f"gs://{bucket_name}/{actual_directory}"

        logger.info(f"✅ Direct path validated successfully: {actual_gcs_path}")
        return actual_gcs_path

    except Exception as e:
        logger.error(f"Error during direct path validation: {e}")
        return None

def convert_stage1_to_stage2_path(stage1_path: str) -> str:
    """
    Convert stage1 path to stage2 path
    
    Args:
        stage1_path: Stage1 GCS path
        
    Returns:
        str: Stage2 GCS path
    """
    return stage1_path.replace(config['gcs']['stage1_prefix'], config['gcs']['stage2_prefix'])

def discover_stage1_directories(gcs_path: str) -> List[str]:
    """
    Discover all directories containing JSON files under the given GCS path
    
    Args:
        gcs_path: GCS path (e.g., gs://bucket/stage_1/subjects/biology)
        
    Returns:
        List[str]: List of directory paths containing JSON files
    """
    logger.info(f"🔍 Starting directory discovery for: {gcs_path}")
    try:
        bucket_name, prefix = parse_gcs_path(gcs_path)
        logger.info(f"📂 Parsed GCS path - bucket: '{bucket_name}', prefix: '{prefix}'")
        bucket = storage_client.bucket(bucket_name)
        
        # List all blobs under the prefix
        logger.info(f"📋 Listing blobs with prefix: '{prefix}'")
        try:
            blobs = list(bucket.list_blobs(prefix=prefix))
            logger.info(f"✅ Successfully found {len(blobs)} total blobs")
            
            # Log first few blob names for debugging
            for i, blob in enumerate(blobs[:5]):
                logger.info(f"   📄 Example blob {i+1}: {blob.name}")
            if len(blobs) > 5:
                logger.info(f"   ... and {len(blobs) - 5} more blobs")
                
        except Exception as blob_error:
            logger.error(f"❌ Error listing blobs: {blob_error}")
            return []
        
        # Group blobs by their parent directory
        directories = set()
        json_count = 0
        for blob in blobs:
            if blob.name.endswith('.json'):
                # Get the directory path (everything except the filename)
                directory_path = '/'.join(blob.name.split('/')[:-1])
                if directory_path:  # Only add non-empty directory paths
                    directories.add(f"gs://{bucket_name}/{directory_path}")
        
        logger.info(f"Found {len(directories)} directories with JSON files")
        return list(directories)
        
    except Exception as e:
        logger.error(f"Error discovering stage1 directories: {e}")
        return []

def count_json_files_in_gcs_dir(gcs_path: str) -> int:
    """
    Count the number of JSON files in a GCS directory.
    
    Args:
        gcs_path: GCS directory path.
        
    Returns:
        int: Number of JSON files found.
    """
    try:
        bucket_name, prefix = parse_gcs_path(gcs_path)
        bucket = storage_client.bucket(bucket_name)
        
        # Ensure prefix ends with a slash to avoid matching parent directories
        if not prefix.endswith("/"):
            prefix += "/"
        
        # List all blobs with this prefix
        blobs = bucket.list_blobs(prefix=prefix)
        
        # Count JSON files
        json_count = sum(1 for blob in blobs if blob.name.endswith(".json"))
        return json_count
        
    except Exception as e:
        logger.error(f"Error counting JSON files in GCS directory: {e}")
        return 0

def process_page_stage2(page_data: Dict, original_blob_name: str, stage1_gcs_path: str) -> Dict[str, Any]:
    """
    Correct page OCR results with ChatGPT and save
    
    Args:
        page_data: Page OCR result data
        original_blob_name: Original blob name (e.g., "TOEFL/stage1/2010_1_B/page_7.json")
        stage1_gcs_path: Stage1 GCS directory path (e.g., "gs://bucket/stage_1/subjects/biology/2024_exam")
        
    Returns:
        Dict: Processing results
    """
    # Extract page number from original filename
    filename = original_blob_name.split("/")[-1]
    page_number = extract_page_number_from_filename(filename)
    
    if page_number is None:
        # If page number can't be extracted, get from page data or use default
        page_number = page_data.get("page", 0)
        logger.warning(f"Could not extract page number from filename {filename}. Using page data or default value {page_number}.")
    
    # Extract regions data and convert to JSON string for AI processing
    regions_data = page_data.get("regions", [])

    if not regions_data:
        logger.warning(f"No regions found in page data for {original_blob_name}")
        return {
            "success": False,
            "error": "No regions found in page data",
            "page_number": page_number
        }

    # Convert regions to JSON string for individual processing
    regions_json_str = json.dumps(regions_data, ensure_ascii=False, indent=2)
    
    # Process regions individually with ChatGPT
    correction_result = chatgpt_correct_text(regions_json_str)
    
    # Create stage2 result data with same structure as stage1
    # Add unique IDs to regions
    regions_with_ids = []
    for i, region in enumerate(correction_result["corrected_regions"]):
        region_with_id = region.copy()
        region_with_id["id"] = f"page_{page_number}_region_{i}"
        regions_with_ids.append(region_with_id)
    
    logger.info(f"Added IDs to {len(regions_with_ids)} regions (page_{page_number}_region_0 to page_{page_number}_region_{len(regions_with_ids)-1})")
    
    stage2_data = {
        "page": page_number,
        "regions": regions_with_ids
    }
    
    # Copy other fields from original data (except text, regions)
    for key, value in page_data.items():
        if key not in ["text", "regions"]:  # Don't copy original text field
            stage2_data[f"original_{key}"] = value
    
    # Create stage2 blob path
    stage2_filename = f"page_{page_number:03d}.json"
    stage2_gcs_path = convert_stage1_to_stage2_path(stage1_gcs_path)
    bucket_name, stage2_prefix = parse_gcs_path(stage2_gcs_path)
    stage2_blob_path = f"{stage2_prefix}/{stage2_filename}"
    
    # Save to GCS
    saved_url = save_json_to_gcs(stage2_data, stage2_blob_path)
    
    if saved_url:
        logger.info(f"Stage2 processing complete for page {page_number}: {saved_url}")
        return {
            "success": True,
            "page_number": page_number,
            "saved_url": saved_url,
            "regions_processed": len(correction_result["corrected_regions"])
        }
    else:
        logger.error(f"Failed to save stage2 result for page {page_number}")
        return {
            "success": False,
            "error": "Failed to save to GCS",
            "page_number": page_number
        }

def process_folder_stage2(stage1_gcs_path: str) -> Dict[str, Any]:
    """
    Process all pages in a stage1 directory for stage2
    
    Args:
        stage1_gcs_path: Full GCS path to stage1 directory (e.g., "gs://bucket/stage_1/subjects/biology/2024_exam")
        
    Returns:
        Dict: Processing results summary
    """
    logger.info(f"Processing directory: {stage1_gcs_path}")
    
    # Count JSON files in Stage 1 directory
    num_stage1_files = count_json_files_in_gcs_dir(stage1_gcs_path)

    # Count JSON files in Stage 2 directory
    stage2_gcs_path = convert_stage1_to_stage2_path(stage1_gcs_path)
    num_stage2_files = count_json_files_in_gcs_dir(stage2_gcs_path)

    # Skip if Stage 2 is already complete
    if num_stage1_files > 0 and num_stage1_files == num_stage2_files:
        logger.info(f"Stage 2 already complete for {stage1_gcs_path}, skipping.")
        logger.info(f"  (Found {num_stage1_files} files in Stage 1 and {num_stage2_files} in Stage 2)")
        return {
            "success": True,
            "skipped": True,
            "reason": "Stage 2 already complete (file counts match)",
            "directory": stage1_gcs_path
        }
    
    # List all JSON files in the stage1 directory
    try:
        bucket_name, prefix = parse_gcs_path(stage1_gcs_path)
        bucket = storage_client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        # Filter JSON files
        json_blobs = [blob for blob in blobs if blob.name.endswith('.json')]
        
        if not json_blobs:
            logger.warning(f"No JSON files found in {stage1_gcs_path}")
            return {
                "success": False,
                "error": "No JSON files found",
                "directory": stage1_gcs_path
            }
        
        logger.info(f"Found {len(json_blobs)} JSON files to process")
        
        # Process each page
        results = []
        for blob in json_blobs:
            gcs_url = f"gs://{bucket_name}/{blob.name}"
            page_data = load_json_from_gcs(gcs_url)
            
            if page_data:
                result = process_page_stage2(page_data, blob.name, stage1_gcs_path)
                results.append(result)
            else:
                logger.error(f"Failed to load page data from {gcs_url}")
                results.append({
                    "success": False,
                    "error": "Failed to load page data",
                    "blob_name": blob.name
                })
        
        # Calculate summary
        successful = sum(1 for r in results if r.get("success", False))
        total = len(results)
        
        logger.info(f"Directory processing complete: {successful}/{total} pages processed successfully")
        
        return {
            "success": True,
            "directory": stage1_gcs_path,
            "total_pages": total,
            "successful_pages": successful,
            "failed_pages": total - successful,
            "results": results
        }
        
    except Exception as e:
        logger.error(f"Error processing directory {stage1_gcs_path}: {e}")
        return {
            "success": False,
            "error": str(e),
            "directory": stage1_gcs_path
        }

# find_stage1_folders function removed - replaced with discover_stage1_directories

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="OCR System Stage 2 - ChatGPT Correction (Config-based)")
    
    # Dummy argument to ignore -f argument automatically added by Jupyter/Colab
    parser.add_argument("-f", "--somefile", help="(Jupyter) ignore this argument", default=None)
    
    parser.add_argument("--gcs-path", type=str, required=True, help="GCS path to process (e.g., gs://bucket/stage_1/subjects/biology)")
    parser.add_argument("--dry-run", action="store_true", help="List directories without processing")
    parser.add_argument("--config", default="config.yaml", help="Configuration file path (default: config.yaml)")
    
    # Use parse_known_args() to ignore unknown arguments like -f
    args, unknown = parser.parse_known_args()
    if unknown:
        logger.info(f"Ignored arguments: {unknown}")
    
    logger.info("=== OCR System Stage 2 (ChatGPT Correction) Starting ===")
    
    if not storage_client:
        logger.error("Google Cloud Storage client not initialized. Cannot proceed.")
        return
    
    if not client:
        logger.error("OpenAI client not initialized. Cannot proceed.")
        return
    
    # Validate GCS path
    if not args.gcs_path.startswith("gs://"):
        logger.error("GCS path must start with gs://")
        return
    
    stage1_prefix = config['gcs']['stage1_prefix']
    if stage1_prefix not in args.gcs_path:
        logger.error(f"GCS path must contain '{stage1_prefix}'")
        return
    
    # First, try to validate if the user provided a direct, valid directory path
    validated_path = validate_direct_path(args.gcs_path)

    if validated_path:
        # If direct path is valid, process only that directory
        logger.info(f"Processing single, validated directory: {validated_path}")
        directories_to_process = [validated_path]
    else:
        # If not a direct path, fall back to the original discovery logic for subdirectories
        logger.info(f"Not a direct path. Discovering subdirectories under: {args.gcs_path}")
        directories_to_process = discover_stage1_directories(args.gcs_path)
    
        if not directories_to_process:
            logger.warning("No directories with JSON files found by any method.")
            return
    
    if args.dry_run:
        logger.info("=== Dry Run: Found Stage1 Directories ===")
        for directory in directories_to_process:
            logger.info(f"  {directory}")
        return
    
    # Process all discovered directories
    logger.info(f"Processing {len(directories_to_process)} directories...")
    
    total_directories = len(directories_to_process)
    successful_directories = 0
    
    for i, directory_path in enumerate(directories_to_process, 1):
        logger.info(f"[{i}/{total_directories}] Processing {directory_path}")
        
        result = process_folder_stage2(directory_path)
        
        if result.get("success", False):
            successful_directories += 1
            if result.get("skipped", False):
                logger.info(f"  → Skipped: {result.get('reason', 'Unknown')}")
            else:
                logger.info(f"  → Success: {len(result.get('results', []))} pages processed")
        else:
            logger.error(f"  → Failed: {result.get('error', 'Unknown error')}")
    
    logger.info("=== OCR System Stage 2 Complete ===")
    logger.info(f"Total directories: {total_directories}")
    logger.info(f"Successful directories: {successful_directories}")
    logger.info(f"Failed directories: {total_directories - successful_directories}")

if __name__ == "__main__":
    main()

