#!/usr/bin/env python3
# -*- coding: utf-8 -*-


import os
import re
import cv2
import numpy as np
import json
import time
import hashlib
import base64
import requests
import io
import tempfile
import gc
import yaml
from datetime import datetime
from google.cloud import storage
from google import genai
from google.genai import types
from PIL import Image

# Cache key algorithm constants (not user-tunable; changing invalidates all cached results)
HASH_THUMBNAIL_SIZE = 32
HASH_JPEG_QUALITY = 50

class AdvancedOCR:
    def __init__(self, config_path="config.yaml"):
        """
        Initialize advanced OCR processing class
        
        Args:
            config_path (str): Path to configuration file
        """
        # Load configuration
        self.config = self._load_config(config_path)
        
        # Load environment variables from config
        self._load_environment_variables()
        
        # Set parameters from config
        self.model_path = self.config.get('ocr', {}).get('model_path')
        self.confidence_threshold = self.config['ocr']['confidence_threshold']
        self.use_cache = self.config['ocr']['use_cache']
        self.cache_dir = self.config['ocr']['cache_dir']
        
        # Create cache directory
        if self.use_cache and not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
        
        # Load DocLayout-YOLO model
        try:
            from custom_doclayout_yolo import DocLayoutYOLO
            self.doc_layout_model = DocLayoutYOLO(model_path=self.model_path)
            print("DocLayout-YOLO model loaded successfully")
        except Exception as e:
            print(f"Failed to load DocLayout-YOLO model: {e}")
            self.doc_layout_model = None
        
        # Set up Gemini API
        self._setup_gemini_api()
        
        # Initialize Google Cloud Storage client
        self._setup_gcs_client()
    
    def _load_config(self, config_path):
        """Load configuration from YAML file. Records config_dir for relative path resolution."""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            # Record absolute directory of config file (for resolving relative paths like prompts/)
            config['_config_dir'] = os.path.dirname(os.path.abspath(config_path))
            return config
        except Exception as e:
            print(f"Error loading config file: {e}")
            raise RuntimeError("Failed to load configuration")

    def _load_prompt(self, path):
        """Load prompt text from a file. Relative paths resolved against config_dir."""
        if not os.path.isabs(path):
            path = os.path.join(self.config['_config_dir'], path)
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"Error loading prompt file {path}: {e}")
            raise RuntimeError(f"Failed to load prompt: {path}")

    def _load_environment_variables(self):
        """Load environment variables from .env file specified in config"""
        # Docker environment detection (Docker Environment Fix)
        if os.path.exists('/.dockerenv'):
            print("Running in Docker container - using pre-set environment variables")
            return

        try:
            from dotenv import load_dotenv
            env_file_path = self.config.get('env_file_path')
            
            if env_file_path and os.path.exists(env_file_path):
                load_dotenv(env_file_path)
                print(f"Environment variables loaded from: {env_file_path}")
            else:
                print(f"Warning: .env file not found at: {env_file_path}")
        except ImportError:
            print("Warning: python-dotenv not installed, skipping .env loading")
        except Exception as e:
            print(f"Error loading environment variables: {e}")
    
    def _setup_gemini_api(self):
        """Set up Gemini API"""
        # Get API key from environment variable
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if api_key:
            # Initialize latest Gemini API client
            self.gemini_client = genai.Client(api_key=api_key)
            print("Gemini API client initialized successfully")
        else:
            self.gemini_client = None
            print("Warning: GEMINI_API_KEY environment variable not set")
    
    def _setup_gcs_client(self):
        """Initialize Google Cloud Storage client"""
        try:
            # Get service account info from environment variable
            SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            self.BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME", self.config['gcs']['bucket_name'])
            
            if SERVICE_ACCOUNT_JSON:
                from google.oauth2.service_account import Credentials
                creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON)
                self.storage_client = storage.Client(credentials=creds, project=creds.project_id)
                print("Google Cloud Storage client initialized successfully")
            else:
                self.storage_client = None
                print("Warning: GOOGLE_APPLICATION_CREDENTIALS environment variable not set")
        except Exception as e:
            self.storage_client = None
            print(f"Failed to initialize Google Cloud Storage client: {e}")
    
    def _calculate_image_hash(self, image):
        """
        Calculate image hash
        
        Args:
            image (numpy.ndarray): Image to calculate hash for
            
        Returns:
            str: Image hash string
        """
        # Resize image to reduce memory usage
        small_img = cv2.resize(image, (HASH_THUMBNAIL_SIZE, HASH_THUMBNAIL_SIZE))
        # Convert image to bytes with compression
        _, buffer = cv2.imencode('.jpg', small_img, [cv2.IMWRITE_JPEG_QUALITY, HASH_JPEG_QUALITY])
        # Calculate hash
        image_hash = hashlib.md5(buffer).hexdigest()
        # Release memory immediately
        del small_img, buffer
        return image_hash
    
    def _get_cached_result(self, image_hash, cache_type):
        """
        Get cached result
        
        Args:
            image_hash (str): Image hash
            cache_type (str): Cache type (e.g., 'ocr', 'layout')
            
        Returns:
            dict or None: Cached result or None (cache miss)
        """
        if not self.use_cache:
            return None
        
        cache_file = os.path.join(self.cache_dir, f"{cache_type}_{image_hash}.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading cache file: {e}")
        
        return None
    
    def _save_to_cache(self, image_hash, cache_type, result):
        """
        Save result to cache
        
        Args:
            image_hash (str): Image hash
            cache_type (str): Cache type (e.g., 'ocr', 'layout')
            result (dict): Result to save
        """
        if not self.use_cache:
            return
        
        cache_file = os.path.join(self.cache_dir, f"{cache_type}_{image_hash}.json")
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving to cache: {e}")
    
    def _detect_with_doclayout_yolo(self, image_np):
        """
        Detect document layout using DocLayout-YOLO
        
        Args:
            image_np (numpy.ndarray): Input image
            
        Returns:
            list: List of detected regions
        """
        # Calculate image hash
        image_hash = self._calculate_image_hash(image_np)
        
        # Check cache
        cached_result = self._get_cached_result(image_hash, 'layout')
        if cached_result is not None:
            return cached_result
        
        # Return empty result if DocLayout-YOLO model is not initialized
        if self.doc_layout_model is None:
            print("DocLayout-YOLO model not initialized")
            return []
        
        # Detect with DocLayout-YOLO
        try:
            # Save image to temporary file with compression
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as temp_file:
                temp_path = temp_file.name
                cv2.imwrite(temp_path, image_np, [cv2.IMWRITE_JPEG_QUALITY, self.config['ocr']['image_processing']['jpeg_quality']])
            
            # Use predict method
            results = self.doc_layout_model.predict(temp_path, conf=0.25)
            
            # Filter and format results
            regions = []
            if results and len(results) > 0:
                result = results[0]
                if hasattr(result, 'boxes') and result.boxes is not None:
                    boxes = result.boxes.xyxy.cpu().numpy()
                    classes = result.boxes.cls.cpu().numpy()
                    confs = result.boxes.conf.cpu().numpy()
                    class_names = result.names
                    
                    for i, (box, cls_id, conf) in enumerate(zip(boxes, classes, confs)):
                        x1, y1, x2, y2 = map(int, box)
                        cls_name = class_names[int(cls_id)]
                        
                        if conf >= self.confidence_threshold:
                            regions.append({
                                'type': cls_name,
                                'coords': {
                                    'x': int(x1),
                                    'y': int(y1),
                                    'width': int(x2 - x1),
                                    'height': int(y2 - y1)
                                },
                                'confidence': float(conf)
                            })
            
            # Delete temporary file
            os.unlink(temp_path)
            
            # Merge overlapping regions
            regions = self._merge_overlapping_regions(regions)
            
            # Save to cache
            self._save_to_cache(image_hash, 'layout', regions)
            
            # Memory cleanup
            del results
            gc.collect()
            
            return regions
        except Exception as e:
            print(f"DocLayout-YOLO detection error: {e}")
            return []
    
    def _merge_overlapping_regions(self, regions):
        """
        Merge duplicate or overlapping regions
        
        Args:
            regions (list): List of regions to merge
            
        Returns:
            list: List of merged regions
        """
        if len(regions) <= 1:
            return regions
        
        # Function to calculate IoU
        def calculate_iou(box1, box2):
            # Extract box1 coordinates
            x1, y1, w1, h1 = (
                box1['coords']['x'],
                box1['coords']['y'],
                box1['coords']['width'],
                box1['coords']['height']
            )
            # Extract box2 coordinates
            x2, y2, w2, h2 = (
                box2['coords']['x'],
                box2['coords']['y'],
                box2['coords']['width'],
                box2['coords']['height']
            )

            # Calculate box endpoints
            x1_end, y1_end = x1 + w1, y1 + h1
            x2_end, y2_end = x2 + w2, y2 + h2

            # Calculate intersection area
            x_inter = max(0, min(x1_end, x2_end) - max(x1, x2))
            y_inter = max(0, min(y1_end, y2_end) - max(y1, y2))
            area_inter = x_inter * y_inter

            # Calculate union area
            area1 = w1 * h1
            area2 = w2 * h2
            area_union = area1 + area2 - area_inter

            # Calculate IoU
            if area_union == 0:
                return 0
            return area_inter / area_union

        # Mark regions to keep
        to_keep = [True] * len(regions)

        # Check for duplicate regions
        for i in range(len(regions)):
            if not to_keep[i]:
                continue

            for j in range(i + 1, len(regions)):
                if not to_keep[j]:
                    continue

                # Consider as duplicate if same class and IoU above threshold
                if (
                    regions[i]['type'] == regions[j]['type']
                    and calculate_iou(regions[i], regions[j]) > self.config['ocr']['iou_threshold']
                ):
                    # Remove the one with lower confidence
                    if regions[i]['confidence'] < regions[j]['confidence']:
                        to_keep[i] = False
                        break
                    else:
                        to_keep[j] = False

        # Return only non-duplicate regions
        filtered_regions = []
        for i in range(len(regions)):
            if to_keep[i]:
                filtered_regions.append(regions[i])

        return filtered_regions
    
    def _detect_regions(self, image_np):
        """
        Detect special regions in image
        
        Args:
            image_np (numpy.ndarray): Input image
            
        Returns:
            list: List of detected regions
        """
        # Detect regions with DocLayout-YOLO
        regions = self._detect_with_doclayout_yolo(image_np)
        
        # If no regions, treat entire image as text region
        if not regions:
            height, width = image_np.shape[:2]
            regions = [{
                'type': 'text',
                'coords': {
                    'x': 0,
                    'y': 0,
                    'width': width,
                    'height': height
                },
                'confidence': 1.0
            }]
        
        # Sort regions by Y coordinate
        regions.sort(key=lambda r: r['coords']['y'])
        
        return regions
    
    def _crop_region(self, image, region):
        """
        Extract region from image
        
        Args:
            image (numpy.ndarray): Original image
            region (dict): Region information
            
        Returns:
            numpy.ndarray: Extracted region image
        """
        x, y, w, h = region['coords']['x'], region['coords']['y'], region['coords']['width'], region['coords']['height']
        # Adjust coordinates if they exceed image boundaries
        x = max(0, x)
        y = max(0, y)
        w = min(w, image.shape[1] - x)
        h = min(h, image.shape[0] - y)
        # Use .copy() to create a new memory allocation
        return image[y:y+h, x:x+w].copy()
    
    def _optimize_image_for_api(self, image):
        """
        Optimize image for API calls
        
        Args:
            image (numpy.ndarray): Original image
            
        Returns:
            bytes: Optimized image bytes
        """
        # Check image size and resize if necessary
        h, w = image.shape[:2]
        max_dim = self.config['ocr']['image_processing']['vision_max_dim']  # Maximum dimension limit
        
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            new_w = int(w * scale)
            new_h = int(h * scale)
            image = cv2.resize(image, (new_w, new_h))
        
        # Compress image
        _, buffer = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, self.config['ocr']['image_processing']['jpeg_quality']])
        return buffer.tobytes()
    
    def _process_text_region(self, region_img, region_info):
        """
        Process text region
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        # Calculate image hash
        image_hash = self._calculate_image_hash(region_img)
        
        # Check cache
        cached_result = self._get_cached_result(image_hash, 'text_ocr')
        if cached_result is not None:
            cached_result['coords'] = region_info['coords']
            return cached_result
        
        # Call Google Vision OCR API
        try:
            # Optimize image for API
            image_bytes = self._optimize_image_for_api(region_img)
            
            # API call (using service account credentials)
            from google.cloud import vision
            from google.oauth2.service_account import Credentials
            
            SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            if SERVICE_ACCOUNT_JSON:
                creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON)
                vision_client = vision.ImageAnnotatorClient(credentials=creds)
                
                image = vision.Image(content=image_bytes)
                context = vision.ImageContext(language_hints=self.config['ocr']['language_hints'])
                response = vision_client.text_detection(image=image, image_context=context)
                
                text = ''
                if response.text_annotations:
                    text = response.text_annotations[0].description
                
                processed_result = {
                    'type': 'text',
                    'coords': region_info['coords'],
                    'text': text
                }
                
                # Save to cache
                self._save_to_cache(image_hash, 'text_ocr', processed_result)
                
                # Memory cleanup
                del image_bytes, response
                gc.collect()
                
                return processed_result
            else:
                # API key method (alternative)
                # Encode image as base64
                encoded_image = base64.b64encode(image_bytes).decode('utf-8')
                
                # Prepare API request data
                request_data = {
                    'requests': [
                        {
                            'image': {
                                'content': encoded_image
                            },
                            'features': [
                                {
                                    'type': 'TEXT_DETECTION'
                                }
                            ],
                            'imageContext': {
                                'languageHints': self.config['ocr']['language_hints']
                            }
                        }
                    ]
                }
                
                response = requests.post(
                    'https://vision.googleapis.com/v1/images:annotate',
                    params={'key': os.environ.get('GOOGLE_VISION_API_KEY', '')},
                    json=request_data
                )
                
                # Process response
                if response.status_code == 200:
                    result = response.json()
                    text = ''
                    
                    # Extract text
                    if result['responses'] and result['responses'][0].get('textAnnotations'):
                        text = result['responses'][0]['textAnnotations'][0]['description']
                    
                    processed_result = {
                        'type': 'text',
                        'coords': region_info['coords'],
                        'text': text
                    }
                    
                    # Save to cache
                    self._save_to_cache(image_hash, 'text_ocr', processed_result)
                    
                    # Memory cleanup
                    del image_bytes, response
                    gc.collect()
                    
                    return processed_result
                else:
                    print(f"Google Vision API error: {response.status_code}")
                    return {
                        'type': 'text',
                        'coords': region_info['coords'],
                        'text': ''
                    }
        except Exception as e:
            print(f"Text region processing error: {e}")
            return {
                'type': 'text',
                'coords': region_info['coords'],
                'text': ''
            }
    
    def _process_title_region(self, region_img, region_info):
        """
        Process title region (same as text region)
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        result = self._process_text_region(region_img, region_info)
        result['type'] = 'title'
        return result
    
    def _process_list_region(self, region_img, region_info):
        """
        Process list region (same as text region)
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        result = self._process_text_region(region_img, region_info)
        result['type'] = 'list'
        return result
    
    def _process_formula_region(self, region_img, region_info):
        """
        Process formula region (using MathPix API)
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        # Calculate image hash
        image_hash = self._calculate_image_hash(region_img)
        
        # Check cache
        cached_result = self._get_cached_result(image_hash, 'formula_ocr')
        if cached_result is not None:
            cached_result['coords'] = region_info['coords']
            return cached_result
        
        try:
            # Optimize image for API
            image_bytes = self._optimize_image_for_api(region_img)
            
            # Encode image as base64
            encoded_image = base64.b64encode(image_bytes).decode('utf-8')
            
            # MathPix API call
            mathpix_app_id = os.environ.get("MATHPIX_APP_ID", "")
            mathpix_app_key = os.environ.get("MATHPIX_APP_KEY", "")
            
            if mathpix_app_id and mathpix_app_key:
                headers = {
                    'app_id': mathpix_app_id,
                    'app_key': mathpix_app_key,
                    'Content-type': 'application/json'
                }
                
                data = {
                    'src': f'data:image/jpeg;base64,{encoded_image}',
                    'formats': ['text', 'latex_simplified'],
                    'data_options': {
                        'include_asciimath': True,
                        'include_latex': True
                    }
                }
                
                response = requests.post(
                    'https://api.mathpix.com/v3/text',
                    headers=headers,
                    json=data
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    # Extract formula text
                    formula_text = result.get('text', '')
                    latex_text = result.get('latex_simplified', '')
                    
                    # Create formula content without placeholder tags
                    formula_content = ""
                    if latex_text:
                        formula_content += f"LaTeX: {latex_text}\n"
                    if formula_text:
                        formula_content += f"Text: {formula_text}\n"
                    # Removed placeholder text for cleaner output
                    
                    processed_result = {
                        'type': 'formula',
                        'coords': region_info['coords'],
                        'text': formula_content
                    }
                    
                    # Save to cache
                    self._save_to_cache(image_hash, 'formula_ocr', processed_result)
                    
                    # Memory cleanup
                    del image_bytes, response
                    gc.collect()
                    
                    return processed_result
                else:
                    print(f"MathPix API error: {response.status_code}")
            else:
                print("MathPix API credentials not set")
            
            # Fall back to Google Vision OCR on error
            return self._process_text_region(region_img, region_info)
        except Exception as e:
            print(f"Formula region processing error: {e}")
            
            # Fall back to Google Vision OCR on error
            return self._process_text_region(region_img, region_info)

    def _process_figure_region(self, region_img, region_info):

        """
        Process figure region (using Gemini API)
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        # Calculate image hash
        image_hash = self._calculate_image_hash(region_img)
        
        # Check cache
        cached_result = self._get_cached_result(image_hash, 'figure_ocr')
        if cached_result is not None:
            cached_result['coords'] = region_info['coords']
            return cached_result
        
        # Process figure with Gemini API
        try:
            # Process as text region if Gemini client is not initialized
            if self.gemini_client is None:
                print("Gemini API client not initialized. Processing as text region.")
                return self._process_text_region(region_img, region_info)
            
            # Optimize image (resize and compress)
            h, w = region_img.shape[:2]
            max_dim = self.config['ocr']['image_processing']['gemini_max_dim']  # Recommended max size for Gemini API
            
            if max(h, w) > max_dim:
                scale = max_dim / max(h, w)
                new_w = int(w * scale)
                new_h = int(h * scale)
                region_img_resized = cv2.resize(region_img, (new_w, new_h))
            else:
                region_img_resized = region_img
            
            # Convert image to PIL format
            pil_image = Image.fromarray(cv2.cvtColor(region_img_resized, cv2.COLOR_BGR2RGB))
            
            # Load prompt from file (centralized in prompts/)
            prompt = self._load_prompt(self.config['gemini']['figure_prompt_path'])
            
            # API call (latest method)
            print("Calling Gemini API - processing figure region")

            # Convert image to bytes (memory-efficient method)
            img_byte_arr = io.BytesIO()
            pil_image.save(img_byte_arr, format='JPEG', quality=self.config['ocr']['image_processing']['jpeg_quality'], optimize=True)
            img_bytes = img_byte_arr.getvalue()
            
            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=prompt),
                        types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg")
                    ],
                ),
            ]

            generate_content_config = types.GenerateContentConfig(
                response_mime_type="text/plain",
            )

            response = self.gemini_client.models.generate_content(
                model=self.config['gemini']['model'],
                contents=contents,
                config=generate_content_config,
            )
            
            # Memory cleanup
            del pil_image, img_byte_arr, img_bytes, region_img_resized
            gc.collect()
            
            # Log response
            print(f"Gemini API response type: {type(response)}")
            
            # Process response (improved method)
            gemini_result = {}
            try:
                # Get response text
                response_text = response.text
                print(f"Gemini API response text: {response_text[:100]}...")
                
                # Try to parse JSON
                try:
                    # Extract JSON part using regex
                    json_match = re.search(r'(\{.*\})', response_text, re.DOTALL)
                    if json_match:
                        json_str = json_match.group(1)
                        gemini_result = json.loads(json_str)
                    else:
                        # Construct directly if not in JSON format
                        gemini_result = {
                            "description": response_text,
                            "related_topics": [],
                            "characteristics": ""
                        }
                except Exception as json_error:
                    print(f"JSON parsing error: {json_error}")
                    gemini_result = {
                        "description": response_text,
                        "related_topics": [],
                        "characteristics": ""
                    }
            except Exception as resp_error:
                print(f"Response processing error: {resp_error}")
                gemini_result = {
                    "description": "Error occurred during response processing",
                    "related_topics": [],
                    "characteristics": ""
                }
            
            # Construct result
            description = gemini_result.get("description", "")
            related_topics = gemini_result.get("related_topics", [])
            characteristics = gemini_result.get("characteristics", "")
            
            # Construct final text without placeholder tags
            final_text_parts = [
                # "[Figure content start. ChatGPT should not delete this content. This is important conversion content.]",  # Removed placeholder
                # "",  # Removed empty line
                "## Image Description:",
                description,
                "",
                "## Related Topics:",
                ', '.join(related_topics),
                "",
                "## characteristics:",
                characteristics,
                # "",  # Removed empty line
                # "[Figure content end]"  # Removed placeholder
            ]
            final_text = "\n".join(final_text_parts)
            
            processed_result = {
                'type': 'figure',
                'coords': region_info['coords'],
                # 'description': description,  # Removed: duplicate of text content
                # 'educational_value': educational_value,  # Removed: duplicate of text content
                # 'related_topics': related_topics,  # Removed: duplicate of text content
                # 'exam_relevance': exam_relevance,  # Removed: duplicate of text content
                'text': final_text
            }
            
            # Save to cache
            self._save_to_cache(image_hash, 'figure_ocr', processed_result)
            
            # Memory cleanup
            del response, response_text, gemini_result, final_text_parts
            gc.collect()
            
            return processed_result
        except Exception as e:
            print(f"Figure region processing error: {e}")
            
            # Fall back to Google Vision OCR on error
            return self._process_text_region(region_img, region_info)
    
    def _process_table_region(self, region_img, region_info):
        """
        Process table region (using Gemini API)
        
        Args:
            region_img (numpy.ndarray): Region image
            region_info (dict): Region information
            
        Returns:
            dict: Processed region information
        """
        # Calculate image hash
        image_hash = self._calculate_image_hash(region_img)
        
        # Check cache
        cached_result = self._get_cached_result(image_hash, 'table_ocr')
        if cached_result is not None:
            cached_result['coords'] = region_info['coords']
            return cached_result
        
        # Process table with Gemini API
        try:
            # Process as text region if Gemini client is not initialized
            if self.gemini_client is None:
                print("Gemini API client not initialized. Processing as text region.")
                return self._process_text_region(region_img, region_info)
            
            # Optimize image (resize and compress)
            h, w = region_img.shape[:2]
            max_dim = self.config['ocr']['image_processing']['gemini_max_dim']  # Recommended max size for Gemini API
            
            if max(h, w) > max_dim:
                scale = max_dim / max(h, w)
                new_w = int(w * scale)
                new_h = int(h * scale)
                region_img_resized = cv2.resize(region_img, (new_w, new_h))
            else:
                region_img_resized = region_img
            
            # Convert image to PIL format
            pil_image = Image.fromarray(cv2.cvtColor(region_img_resized, cv2.COLOR_BGR2RGB))
            
            # Load prompt from file (centralized in prompts/)
            prompt = self._load_prompt(self.config['gemini']['table_prompt_path'])
            
            # API call (latest method)
            print("Calling Gemini API - processing table region")

            # Convert image to bytes (memory-efficient method)
            img_byte_arr = io.BytesIO()
            pil_image.save(img_byte_arr, format='JPEG', quality=self.config['ocr']['image_processing']['jpeg_quality'], optimize=True)
            img_bytes = img_byte_arr.getvalue()

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=prompt),
                        types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg")
                    ],
                ),
            ]

            generate_content_config = types.GenerateContentConfig(
                response_mime_type="text/plain",
            )

            response = self.gemini_client.models.generate_content(
                model=self.config['gemini']['model'],
                contents=contents,
                config=generate_content_config,
            )
            
            # Memory cleanup
            del pil_image, img_byte_arr, img_bytes, region_img_resized
            gc.collect()
            
            # Process response
            gemini_result = {}
            try:
                # Get response text
                response_text = response.text
                print(f"Gemini API response text: {response_text[:100]}...")
                
                # Try to parse JSON
                try:
                    # Extract JSON part using regex
                    json_match = re.search(r'(\{.*\})', response_text, re.DOTALL)
                    if json_match:
                        json_str = json_match.group(1)
                        gemini_result = json.loads(json_str)
                    else:
                        # Construct directly if not in JSON format
                        gemini_result = {
                            "table_markdown": response_text,
                            "description": "",
                            "headers": [],
                            "row_count": 0,
                            "column_count": 0
                        }
                except Exception as json_error:
                    print(f"JSON parsing error: {json_error}")
                    gemini_result = {
                        "table_markdown": response_text,
                        "description": "",
                        "headers": [],
                        "row_count": 0,
                        "column_count": 0
                    }
            except Exception as resp_error:
                print(f"Response processing error: {resp_error}")
                gemini_result = {
                    "table_markdown": "Error occurred during response processing",
                    "description": "",
                    "headers": [],
                    "row_count": 0,
                    "column_count": 0
                }
            
            # Construct result
            table_markdown = gemini_result.get("table_markdown", "")
            description = gemini_result.get("description", "")
            headers = gemini_result.get("headers", [])
            row_count = gemini_result.get("row_count", 0)
            column_count = gemini_result.get("column_count", 0)
            
            # Construct final text (memory-efficient method)
            final_text_parts = [
                # "[Table content start. ChatGPT should not delete this content. This is important conversion content.]",  # Removed placeholder
                # "",  # Removed empty line
                "## Table Description:",
                description,
                "",
                "## Table Content:",
                table_markdown,
                "",
                f"## Table Info: {row_count} rows × {column_count} columns",
                # "",  # Removed empty line
                # "[Table content end]"  # Removed placeholder
            ]
            final_text = "\n".join(final_text_parts)
            
            processed_result = {
                'type': 'table',
                'coords': region_info['coords'],
                # 'table_markdown': table_markdown,  # Removed: duplicate of text content
                # 'description': description,  # Removed: duplicate of text content
                # 'headers': headers,  # Removed: duplicate of text content
                # 'row_count': row_count,  # Removed: duplicate of text content
                # 'column_count': column_count,  # Removed: duplicate of text content
                'text': final_text
            }
            
            # Save to cache
            self._save_to_cache(image_hash, 'table_ocr', processed_result)
            
            # Memory cleanup
            del response, response_text, gemini_result, final_text_parts
            gc.collect()
            
            return processed_result
        except Exception as e:
            print(f"Table region processing error: {e}")
            
            # Fall back to Google Vision OCR on error
            return self._process_text_region(region_img, region_info)
    
    def _process_regions(self, image_np, regions):
        """
        Process detected regions
        
        Args:
            image_np (numpy.ndarray): Original image
            regions (list): List of detected regions
            
        Returns:
            list: List of processed regions
        """
        processed_regions = []
        
        # Set to store coordinates of already processed regions
        processed_coords = set()
        
        for region in regions:
            # Convert region coordinates to string for duplicate checking
            c = region['coords']
            region_key = f"{c['x']}_{c['y']}_{c['width']}_{c['height']}"
            
            # Skip if already processed
            if region_key in processed_coords:
                continue
            
            # Extract region image
            region_img = self._crop_region(image_np, region)
            
            # Process based on region type
            if region['type'] == 'text':
                processed_region = self._process_text_region(region_img, region)
            elif region['type'] == 'title':
                processed_region = self._process_title_region(region_img, region)
            elif region['type'] == 'list':
                processed_region = self._process_list_region(region_img, region)
            elif region['type'] == 'table':
                processed_region = self._process_table_region(region_img, region)
            elif region['type'] == 'figure':
                processed_region = self._process_figure_region(region_img, region)
            elif region['type'] == 'isolate_formula':
                processed_region = self._process_formula_region(region_img, region)
            else:
                # Process unknown types as text
                processed_region = self._process_text_region(region_img, region)
            
            # Add processed region
            processed_regions.append(processed_region)
            
            # Store processed region coordinates
            processed_coords.add(region_key)
            
            # Memory cleanup
            del region_img
            gc.collect()
        
        # Sort by Y coordinate
        processed_regions.sort(key=lambda r: r['coords']['y'])
        
        return processed_regions
    
    def _combine_processed_regions(self, processed_regions):
        """
        Combine processed regions to generate final text
        
        Args:
            processed_regions (list): List of processed regions
            
        Returns:
            str: Combined text
        """
        # Memory-efficient string building
        text_parts = []
        
        for region in processed_regions:
            if 'text' in region and region['text']:
                text_parts.append(region['text'])
                text_parts.append("\n\n")
        
        return ''.join(text_parts).strip()
    
    def _upload_to_gcs(self, data, gcs_path):
        """
        Upload results to GCS
        
        Args:
            data (dict): Data to upload
            gcs_path (str): GCS path
            
        Returns:
            bool: Upload success status
        """
        if not self.storage_client:
            print(f"GCS client not initialized, skipping upload: {gcs_path}")
            return False
        
        try:
            bucket = self.storage_client.bucket(self.BUCKET_NAME)
            blob = bucket.blob(gcs_path)
            
            # Serialize JSON data (memory-efficient method)
            json_data = json.dumps(data, ensure_ascii=False, indent=2)
            
            # Upload
            blob.upload_from_string(json_data, content_type="application/json")
            print(f"GCS upload complete: gs://{self.BUCKET_NAME}/{gcs_path}")
            
            # Memory cleanup
            del json_data
            gc.collect()
            
            return True
        
        except Exception as e:
            print(f"GCS upload error: {e}")
            return False
    
    def process_image(self, image_path):
        """
        Main image processing function
        
        Args:
            image_path (str): Path to image file
            
        Returns:
            dict: Processing results
        """
        try:
            # Load image
            image_np = cv2.imread(image_path)
            if image_np is None:
                print(f"Failed to load image: {image_path}")
                return None
            
            print(f"Processing image: {image_path}")
            print(f"Image size: {image_np.shape}")
            
            # Detect regions
            regions = self._detect_regions(image_np)
            print(f"Detected {len(regions)} regions")
            
            # Process regions
            processed_regions = self._process_regions(image_np, regions)
            print(f"Processed {len(processed_regions)} regions")
            
            # Combine text - DISABLED for simplified output
            # combined_text = self._combine_processed_regions(processed_regions)  # Removed: duplicate of regions content
            combined_text = ""  # Simplified output: no text combination needed
            
            # Create result - simplified structure
            result = {
                # 'image_path': image_path,  # Removed: unnecessary metadata
                'regions': processed_regions,
                # 'text': combined_text,  # Removed: duplicate of regions content
                # 'processing_timestamp': datetime.now().isoformat()  # Removed: unnecessary metadata
            }
            
            # Memory cleanup
            del image_np
            gc.collect()
            
            return result
        
        except Exception as e:
            print(f"Image processing error: {e}")
            return None
    
    def process_pdf(self, pdf_path, base_input_dir=None):
        """
        Process PDF file
        
        Args:
            pdf_path (str): Path to PDF file
            
        Returns:
            dict: Processing results
        """
        try:
            from pdf2image import convert_from_path
            
            # Get total page count without loading images (Memory Optimization)
            print(f"Getting PDF info: {pdf_path}")
            from pdf2image import pdfinfo_from_path
            info = pdfinfo_from_path(pdf_path, userpw=None, poppler_path=None)
            total_pages = info["Pages"]
            print(f"PDF has {total_pages} pages. Starting memory-optimized processing.")
            
            # Extract PDF filename and subject name (from filename or use default) - 구 버전 로직 복원
            pdf_file = os.path.basename(pdf_path)
            pdf_name = os.path.splitext(pdf_file)[0]
            
            # Calculate relative path from base input directory
            if base_input_dir:
                # Get relative path from base input directory
                pdf_dir = os.path.dirname(pdf_path)
                relative_path = os.path.relpath(pdf_dir, base_input_dir)
                # Handle case where file is directly in input_dir
                if relative_path == '.':
                    relative_path = ''
                print(f"Calculated relative path: {relative_path}")
            else:
                # For Docker: extract relative path from container path
                if "/app/input/" in pdf_path:
                    # Extract path after /app/input/
                    relative_path = os.path.dirname(pdf_path).replace("/app/input/", "").replace("/app/input", "")
                    if relative_path.startswith("/"):
                        relative_path = relative_path[1:]
                    print(f"Docker mode - extracted relative path: {relative_path}")
                else:
                    # Fallback to old logic
                    relative_path = pdf_file.replace(".pdf", "").split("_")[-1] if "_" in pdf_file else "Unknown"
                    print(f"Using fallback logic, extracted subject: {relative_path}")
            
            # Process each page
            all_results = []
            
            # Process each page individually (Memory Optimization)
            for page_num in range(1, total_pages + 1):
                print(f"Processing page {page_num}/{total_pages}")
                
                # Convert only current page to image
                page_images = convert_from_path(pdf_path, dpi=self.config['ocr']['pdf_dpi'], first_page=page_num, last_page=page_num)
                image = page_images[0]  # Get the single page image
                
                # Convert PIL image to numpy array
                image_np = np.array(image)
                image_np = cv2.cvtColor(image_np, cv2.COLOR_RGB2BGR)
                
                # Detect regions
                regions = self._detect_regions(image_np)
                print(f"Page {page_num}: Detected {len(regions)} regions")
                
                # Process regions
                processed_regions = self._process_regions(image_np, regions)
                print(f"Page {page_num}: Processed {len(processed_regions)} regions")
                
                # Combine text - DISABLED for simplified output
                # combined_text = self._combine_processed_regions(processed_regions)  # Removed: duplicate of regions content
                combined_text = ""  # Simplified output: no text combination needed
                
                # Create page result - simplified structure
                page_result = {
                    'page': page_num,
                    'regions': processed_regions,
                    # 'text': combined_text,  # Removed: duplicate of regions content
                    # 'processing_timestamp': datetime.now().isoformat()  # Removed: unnecessary metadata
                }
                
                # Upload to GCS with dynamic path based on directory structure
                stage1_prefix = self.config['gcs']['stage1_prefix']
                if relative_path:
                    gcs_path = f"{stage1_prefix}/{relative_path}/{pdf_name}/page_{page_num:03d}.json"
                else:
                    gcs_path = f"{stage1_prefix}/{pdf_name}/page_{page_num:03d}.json"
                self._upload_to_gcs(page_result, gcs_path)
                
                all_results.append(page_result)
                
                # Memory cleanup (Enhanced for Memory Optimization)
                del image, page_images, image_np, regions, processed_regions
                gc.collect()
            
            # Create summary result
            summary_result = {
                'pdf_path': pdf_path,
                'total_pages': total_pages,
                'pages': all_results,
                'processing_timestamp': datetime.now().isoformat()
            }
            
            # Memory cleanup (Memory Optimization - no longer needed)
            # del images  # Not needed as we process pages individually
            gc.collect()
            
            return summary_result
        
        except Exception as e:
            print(f"PDF processing error: {e}")
            return None


def main():
    """Main function for command line execution"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Advanced OCR Processing")
    parser.add_argument("--input", help="Input PDF file or directory")
    parser.add_argument("--config", default="config.yaml", help="Configuration file path")
    parser.add_argument("--base-input-dir", help="Base input directory for relative path calculation")
    
    args = parser.parse_args()
    
    # Initialize OCR processor
    ocr = AdvancedOCR(config_path=args.config)

    # Input is now required (no config default)
    if not args.input:
        print("❌ Error: --input argument is required")
        print("Please specify input file or directory path using --input")
        return
    
    # Process input
    if os.path.isfile(args.input):
        # Single PDF file
        if args.input.lower().endswith('.pdf'):
            # Dynamically determine base input directory from provided path
            if "/input/" in args.input:
                # Extract base directory up to "/input"
                base_input_dir = args.input.split("/input/")[0] + "/input"
            elif args.input.endswith("/input"):
                # Path ends with "/input"
                base_input_dir = args.input
            else:
                # Fallback: use parent directory
                base_input_dir = os.path.dirname(args.input)
                print(f"Warning: Could not detect '/input/' in path, using fallback: {base_input_dir}")

            print(f"Base input directory: {base_input_dir}")
            result = ocr.process_pdf(args.input, base_input_dir)
            if result:
                print(f"Processing complete: {result['total_pages']} pages processed")
            else:
                print("Processing failed")
        else:
            print("Unsupported file format")
    elif os.path.isdir(args.input):
        # Directory of PDF files
        pdf_files = [f for f in os.listdir(args.input) if f.lower().endswith('.pdf')]
        print(f"Found {len(pdf_files)} PDF files")
        
        # Use provided base_input_dir or fallback to args.input
        base_input_dir = args.base_input_dir if args.base_input_dir else args.input
        print(f"Using base input directory: {base_input_dir}")
        
        for pdf_file in pdf_files:
            pdf_path = os.path.join(args.input, pdf_file)
            print(f"Processing: {pdf_file}")
            
            result = ocr.process_pdf(pdf_path, base_input_dir)
            if result:
                print(f"Complete: {result['total_pages']} pages processed")
            else:
                print("Processing failed")
    else:
        print("Input path does not exist")


if __name__ == "__main__":
    main()

