#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Safe Docker Build Script
- Uses hardcoded Dockerfile (proven to work)
- Smart config.yaml finding
- Simple and reliable
"""

import os
import yaml
import subprocess
import argparse
import logging
import shutil
import tempfile

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def find_config_file(start_dir=None):
    """Smart config.yaml finder"""
    if start_dir is None:
        start_dir = os.getcwd()
    
    # Search upwards in directory tree
    current_dir = start_dir
    for _ in range(10):  # Limit search depth
        config_path = os.path.join(current_dir, "config.yaml")
        if os.path.exists(config_path):
            logger.info(f"Found config file: {config_path}")
            return os.path.abspath(config_path)
        
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:  # Reached root
            break
        current_dir = parent_dir
    
    logger.error("config.yaml not found")
    return None

def resolve_file_path(file_path, config_dir):
    """Resolve file path relative to config directory"""
    if os.path.isabs(file_path):
        return file_path if os.path.exists(file_path) else None
    
    # Try relative to config directory
    config_relative_path = os.path.join(config_dir, file_path)
    if os.path.exists(config_relative_path):
        return config_relative_path
    
    # Try relative to current directory
    if os.path.exists(file_path):
        return os.path.abspath(file_path)
    
    return None

def load_config(config_path=None):
    """Load configuration from YAML file"""
    if config_path is None:
        config_path = find_config_file()
        if config_path is None:
            return None
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        config['_config_dir'] = os.path.dirname(os.path.abspath(config_path))
        logger.info(f"Config directory: {config['_config_dir']}")
        
        return config
    except Exception as e:
        logger.error(f"Error loading config file: {e}")
        return None

def check_source_files(config):
    """Check if all source files exist"""
    docker_config = config.get('docker', {})
    source_files = docker_config.get('source_files', {})
    config_dir = config.get('_config_dir', os.getcwd())
    
    missing_files = []
    resolved_paths = {}
    
    for file_type, file_path in source_files.items():
        resolved_path = resolve_file_path(file_path, config_dir)
        
        if resolved_path:
            resolved_paths[file_type] = resolved_path
            logger.info(f"✓ Found {file_type}: {resolved_path}")
        else:
            missing_files.append(f"{file_type}: {file_path}")
    
    if missing_files:
        logger.error("✗ Missing source files:")
        for missing in missing_files:
            logger.error(f"  - {missing}")
        return False, {}
    
    logger.info("✓ All source files found!")
    return True, resolved_paths

def create_build_context(resolved_paths):
    """Create temporary build context"""
    temp_dir = tempfile.mkdtemp(prefix='docker_build_')
    logger.info(f"Created build context: {temp_dir}")

    try:
        for file_type, source_path in resolved_paths.items():
            if file_type == 'dockerfile':
                dest_path = os.path.join(temp_dir, 'Dockerfile')
            else:
                dest_path = os.path.join(temp_dir, os.path.basename(os.path.normpath(source_path)))

            if os.path.isdir(source_path):
                shutil.copytree(source_path, dest_path)
                logger.info(f"Copied directory {os.path.basename(os.path.normpath(source_path))}")
            else:
                shutil.copy2(source_path, dest_path)
                logger.info(f"Copied {os.path.basename(source_path)}")

        return temp_dir

    except Exception as e:
        logger.error(f"Error creating build context: {e}")
        shutil.rmtree(temp_dir, ignore_errors=True)
        return None

def build_docker_image(config, build_context_dir, no_cache=False):
    """Build Docker image"""
    try:
        docker_config = config.get('docker', {})
        image_name = docker_config.get('image_name', 'ocr-system')
        
        # Simple build command (no build args needed for hardcoded Dockerfile)
        cmd = ['docker', 'build', '-t', image_name]
        
        if no_cache:
            cmd.append('--no-cache')
        
        cmd.extend(['-f', 'Dockerfile', '.'])
        
        logger.info(f"Building Docker image: {image_name}")
        logger.info(f"Command: {' '.join(cmd)}")
        
        # Change to build context and execute
        original_cwd = os.getcwd()
        os.chdir(build_context_dir)
        
        try:
            subprocess.run(cmd, check=True)
            logger.info("✓ Docker image built successfully!")
            return True
        
        finally:
            os.chdir(original_cwd)
        
    except subprocess.CalledProcessError as e:
        logger.error(f"✗ Docker build failed: {e}")
        return False
    except Exception as e:
        logger.error(f"✗ Error during build: {e}")
        return False

def cleanup_build_context(build_context_dir):
    """Clean up temporary build context"""
    if build_context_dir and os.path.exists(build_context_dir):
        shutil.rmtree(build_context_dir, ignore_errors=True)
        logger.info(f"Cleaned up build context")

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Safe Docker build script")
    parser.add_argument("--config", help="Config file path (auto-detected if not specified)")
    parser.add_argument("--no-cache", action="store_true", help="Build without cache")
    parser.add_argument("--check-files", action="store_true", help="Check source files only")
    parser.add_argument("--find-config", action="store_true", help="Find config file only")
    parser.add_argument("--keep-context", action="store_true", help="Keep build context for debugging")
    
    args = parser.parse_args()
    
    # Find config only
    if args.find_config:
        config_path = find_config_file()
        return 0 if config_path else 1
    
    # Load config
    config = load_config(args.config)
    if not config:
        logger.error("Failed to load configuration")
        return 1
    
    # Check files
    files_ok, resolved_paths = check_source_files(config)
    if not files_ok:
        return 1
    
    if args.check_files:
        logger.info("All files are ready for build!")
        return 0
    
    # Create build context
    build_context_dir = create_build_context(resolved_paths)
    if not build_context_dir:
        return 1
    
    try:
        # Build image
        success = build_docker_image(config, build_context_dir, args.no_cache)
        
        if success:
            docker_config = config.get('docker', {})
            image_name = docker_config.get('image_name', 'ocr-system')
            logger.info("=" * 50)
            logger.info(f"✓ BUILD COMPLETE")
            logger.info(f"✓ Image: {image_name}")
            logger.info("=" * 50)
            return 0
        else:
            logger.error("=" * 50)
            logger.error("✗ BUILD FAILED")
            logger.error("=" * 50)
            return 1
    
    finally:
        if not args.keep_context:
            cleanup_build_context(build_context_dir)
        else:
            logger.info(f"Build context kept at: {build_context_dir}")

if __name__ == "__main__":
    exit(main())

