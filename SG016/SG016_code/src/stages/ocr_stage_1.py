#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
ML OCR System - Docker Container Execution Version (Config-based)
"""

import os
import json
import logging
import subprocess
import argparse
import yaml
from datetime import datetime
from dotenv import load_dotenv

# ----------------------------
# [1] Config Loader
# ----------------------------
def load_config(config_path="config.yaml"):
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        print(f"Error loading config file: {e}")
        return None

# Load configuration
config = load_config()
if not config:
    raise RuntimeError("Failed to load configuration")

# Load environment variables
load_dotenv(config['env_file_path'])

# ----------------------------
# [2] Log Configuration
# ----------------------------
logging.basicConfig(
    level=getattr(logging, config['logging']['level']),
    format=config['logging']['format'],
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ----------------------------
# [3] Docker Container Execution Function
# ----------------------------
def run_docker_container(input_dir, output_dir, credentials_dir, image_name):
    """
    Run Docker container to perform OCR processing.
    
    Args:
        input_dir (str): Host-side PDF file directory path
        output_dir (str): Host-side OCR results/logs storage directory path
        credentials_dir (str): Host-side Google Cloud credentials directory
        image_name (str): Docker image name to use
    
    Returns:
        bool: Success status
    """
    gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
    
    try:
        # Convert to absolute paths
        input_dir = os.path.abspath(input_dir)
        output_dir = os.path.abspath(output_dir)
        credentials_dir = os.path.abspath(credentials_dir)
        
        # Check and create directories
        os.makedirs(output_dir, exist_ok=True)
        
        # Check input directory
        if not os.path.exists(input_dir):
            logger.error(f"Input directory does not exist: {input_dir}")
            return False
        
        # Check PDF files
        extensions = config['ocr']['file_extensions']
        pdf_files = []
        for ext in extensions:
            pdf_files.extend([os.path.join(input_dir, f) for f in os.listdir(input_dir) if f.lower().endswith(ext)])
        
        logger.info(f"Number of PDF files found in input directory: {len(pdf_files)}")
        if len(pdf_files) > 0:
            max_display = config['ocr']['max_display_files']
            logger.info(f"PDF file list (max {max_display}): {pdf_files[:max_display]}")
        else:
            logger.warning(f"No PDF files in input directory: {input_dir}")
        
        # Check if Docker image exists
        result = subprocess.run(
            ["docker", "images", "-q", image_name], 
            capture_output=True, 
            text=True
        )
        
        if not result.stdout.strip():
            logger.info(f"Docker image '{image_name}' not found. Starting build.")
            docker_dir = config['directories']['docker_build']
            subprocess.run(
                ["docker", "build", "-t", image_name, docker_dir],
                check=True
            )
            logger.info(f"Docker image '{image_name}' build complete")
        
        # Build Docker command
        cmd_list = ["docker", "run", "--rm"]
        
        # Add GPU support if enabled
        if config['docker']['gpu_enabled']:
            cmd_list.extend(["--gpus", "all"])
            cmd_list.extend(["--runtime", config['docker']['runtime']])
        
        # Add NVIDIA environment variables
        nvidia_settings = config['docker']['nvidia_settings']
        cmd_list.extend(["-e", f"NVIDIA_VISIBLE_DEVICES={nvidia_settings['visible_devices']}"])
        cmd_list.extend(["-e", f"NVIDIA_DRIVER_CAPABILITIES={nvidia_settings['driver_capabilities']}"])
        
        # Add volume mounts
        container_paths = config['docker']['container_paths']
        cmd_list.extend(["-v", f"{output_dir}:{container_paths['output']}"])
        cmd_list.extend(["-v", f"{credentials_dir}:{container_paths['credentials']}"])
        
        # Add environment variables
        cmd_list.extend(["-e", f"PDF_FOLDER={container_paths['input']}"])
        cmd_list.extend(["-e", f"OUTPUT_FOLDER={container_paths['output']}"])
        cmd_list.extend(["-e", "PYTHONUNBUFFERED=1"])
        
        # Google credentials
        google_creds_file = config['credentials']['google_vision_account']
        cmd_list.extend(["-e", f"GOOGLE_APPLICATION_CREDENTIALS={container_paths['credentials']}/{google_creds_file}"])
        
        # GCS settings
        gcs_bucket = os.environ.get("GCS_BUCKET_NAME", config['gcs']['bucket_name'])
        cmd_list.extend(["-e", f"GCS_BUCKET_NAME={gcs_bucket}"])
        
        # Python path
        cmd_list.extend(["-e", f"PYTHONPATH={container_paths['python_path']}"])
        
        # API keys
        gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
        cmd_list.extend(["-e", f"GEMINI_API_KEY={gemini_api_key}"])
        
        # MathPix API keys
        mathpix_app_id = os.environ.get("MATHPIX_APP_ID", "")
        mathpix_app_key = os.environ.get("MATHPIX_APP_KEY", "")
        cmd_list.extend(["-e", f"MATHPIX_APP_ID={mathpix_app_id}"])
        cmd_list.extend(["-e", f"MATHPIX_APP_KEY={mathpix_app_key}"])
        
        # Calculate relative path for Docker container
        if "/input/" in input_dir:
            base_input_dir = input_dir.split("/input/")[0] + "/input"
            relative_path = os.path.relpath(input_dir, base_input_dir)
            if relative_path == ".":
                relative_path = ""
        else:
            base_input_dir = input_dir
            relative_path = ""
        
        # Mount base directory and calculate container path
        cmd_list.extend(["-v", f"{base_input_dir}:{container_paths['input']}"])
        
        # Override Dockerfile CMD with correct path
        if relative_path:
            container_input_path = f"{container_paths['input']}/{relative_path}"
        else:
            container_input_path = container_paths['input']
        
        # Add image name and command (override Dockerfile CMD)
        cmd_list.extend([image_name, "python", container_paths['main_script'], "--config", "/app/config.yaml", "--input", container_input_path, "--base-input-dir", container_paths['input']])

        logger.info("Running Docker container (command hidden for security)")
        
        subprocess.run(cmd_list, check=True)
        logger.info("Docker container execution complete")
        return True

    except subprocess.CalledProcessError as e:
        logger.error(f"Docker container execution failed: {e}")
        return False

    except Exception as e:
        logger.error(f"Error occurred: {e}")
        return False

# ----------------------------
# [4] Main Function
# ----------------------------
def main():
    parser = argparse.ArgumentParser(description="OCR System - Docker (Config-based)")
    
    # Dummy argument to ignore -f argument automatically added by Jupyter/Colab
    parser.add_argument("-f", "--somefile", help="(Jupyter) ignore this argument", default=None)
    
    # Configuration override arguments
    parser.add_argument("--input-dir", required=True,
                        help="Host-side PDF directory for OCR processing")
    parser.add_argument("--output-dir", default="/tmp/ocr_output",
                        help="Host-side temporary output directory (default: /tmp/ocr_output)")
    parser.add_argument("--credentials-dir", default=config['directories']['credentials'],
                        help="Google Cloud credentials directory")
    parser.add_argument("--image-name", default=config['docker']['image_name'],
                        help=f"Docker image name to use (default: {config['docker']['image_name']})")
    parser.add_argument("--config", default="config.yaml",
                        help="Configuration file path (default: config.yaml)")
    
    # Use parse_known_args() to ignore unknown arguments like -f
    args, unknown = parser.parse_known_args()
    if unknown:
        logger.info(f"Ignored arguments: {unknown}")
    
    logger.info("=== OCR System (Docker) Starting ===")
    logger.info(f"Input directory (host): {args.input_dir}")
    logger.info(f"Output directory (host): {args.output_dir}")
    logger.info(f"Credentials directory (host): {args.credentials_dir}")
    logger.info(f"Docker image name: {args.image_name}")
    
    success = run_docker_container(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        credentials_dir=args.credentials_dir,
        image_name=args.image_name
    )
    
    if success:
        logger.info("=== OCR System Complete ===")
    else:
        logger.error("=== OCR System Failed ===")

if __name__ == "__main__":
    main()

