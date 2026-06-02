#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
custom_doclayout_yolo.py
- Performs document layout analysis using the DocLayout-YOLO model.
- Updated for compatibility with PyTorch 2.0.1 or higher.
- Loads the model using the officially recommended method (hf_hub_download or from_pretrained).
- Config-based configuration support.
"""

import os
import torch
import logging
import yaml
from huggingface_hub import hf_hub_download
from doclayout_yolo import YOLOv10

logger = logging.getLogger(__name__)

class DocLayoutYOLO:
    """DocLayout-YOLO model wrapper class"""

    def __init__(self, model_path=None, config_path="config.yaml"):
        """
        Initialize the DocLayout-YOLO model
        
        Args:
            model_path (str, optional): Local model file path.
              If not provided, the pre-trained model will be loaded from Hugging Face Hub.
            config_path (str): Path to configuration file.
        """
        # Load configuration
        self.config = self._load_config(config_path)
        
        # Set model path from parameter or config
        self.model_path = model_path or self.config.get('doclayout_yolo', {}).get('model_path')
        
        # Set device from config or auto-detect
        device_config = self.config.get('doclayout_yolo', {}).get('device', 'auto')
        if device_config == 'auto':
            self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device_config
        
        # Get model settings from config
        self.model_settings = self.config.get('doclayout_yolo', {})
        
        self.model = None
        self.init_model()

    def _load_config(self, config_path):
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            return config
        except Exception as e:
            logger.warning(f"Error loading config file: {e}. Using default settings.")
            return {}

    def init_model(self):
        """Initialize the model"""
        try:
            if self.model_path and os.path.exists(self.model_path):
                # Use the local model file if available
                logger.info(f"Loading local model file: {self.model_path}")
                self.model = YOLOv10(self.model_path)
            else:
                # If a local file is not available, download and load the pre-trained model from Hugging Face Hub
                logger.info("Loading pre-trained model from Hugging Face (using hf_hub_download)")
                
                # Get model settings from config
                repo_id = self.model_settings.get('huggingface_repo_id', "juliozhao/DocLayout-YOLO-DocStructBench")
                filename = self.model_settings.get('huggingface_filename', "doclayout_yolo_docstructbench_imgsz1024.pt")
                
                filepath = hf_hub_download(
                    repo_id=repo_id,
                    filename=filename
                )
                self.model = YOLOv10(filepath)
                # Alternatively, you can use the from_pretrained method as follows:
                # self.model = YOLOv10.from_pretrained("juliozhao/DocLayout-YOLO-DocStructBench")
            logger.info("DocLayout-YOLO model loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize DocLayout-YOLO model: {e}")
            try:
                from ultralytics import YOLO
                
                # Get fallback model settings from config
                fallback_model = self.model_settings.get('fallback_model', "yolov8n.pt")
                
                if self.model_path and os.path.exists(self.model_path):
                    self.model = YOLO(self.model_path)
                else:
                    self.model = YOLO(fallback_model)
                logger.info("Successfully loaded ultralytics YOLO model as an alternative")
                return True
            except Exception as e2:
                logger.error(f"Alternative initialization failed: {e2}")
                self.model = None
                return False

    def predict(self, image_path, imgsz=None, conf=None, device=None):
        """
        Perform layout prediction on the image.
        
        Args:
            image_path (str): Path to the image file.
            imgsz (int, optional): Input image size. If None, uses config default.
            conf (float, optional): Confidence threshold. If None, uses config default.
            device (str, optional): Device to use. If None, uses config default.
            
        Returns:
            list: List of prediction results.
        """
        if self.model is None:
            logger.error("The model is not initialized")
            return []
        
        if not os.path.exists(image_path):
            logger.error(f"Image file does not exist: {image_path}")
            return []
        
        # Use config defaults if parameters not provided
        if imgsz is None:
            imgsz = self.model_settings.get('default_imgsz', 1024)
        if conf is None:
            conf = self.model_settings.get('default_conf', 0.25)
        if device is None:
            device = self.device
        
        try:
            results = self.model.predict(
                source=image_path,
                imgsz=imgsz,
                conf=conf,
                device=device
            )
            return results
        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            return []

