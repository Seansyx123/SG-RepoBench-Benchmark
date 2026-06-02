# SG001: Real-Time Audio Translation Subtitle System

**Domain:** AI Smart Glasses / Real-Time Translation

**Difficulty:** Medium

## Source Repository Abstraction

This task is inspired by an open-source repository with features including:

- Real-time system audio transcription
- English-to-Chinese translation
- Local AI model execution
- Lyrics-style subtitle display
- Model download and verification
- macOS and Windows support
- Tauri frontend and Rust backend

## Requirement

Develop a real-time audio translation subtitle system for AI smart glasses.

The system receives system audio or microphone audio from a smart glasses device or a paired desktop device, segments the audio stream, transcribes speech into text, translates the recognized text into the target language, and renders subtitle-style translation results on the glasses display.

The repository should include modules for audio capture, audio buffering and segmentation, speech transcription, translation model management, subtitle rendering, translation history management, and model download and verification.

If audio input is available and the required transcription and translation models are ready, the system should transcribe the audio, translate the recognized text, display the translated subtitle, and store the translation history. If audio input is unavailable, the speech segment is blank, or required models are missing, the system should avoid producing unreliable subtitles and should guide the user to model setup or display a safe empty result.

The system must ensure that translated subtitles are displayed only when audio input is valid and both transcription and translation models are ready.

## Expected Modules

- Audio Capture Module
- Audio Segmentation Module
- Speech Transcription Module
- Translation Module
- Model Management Module
- Subtitle Rendering Module
- Translation History Module
- Application Status Module

## Expected APIs

- `startAudioCapture`
- `stopAudioCapture`
- `segmentAudioStream`
- `transcribeSpeech`
- `translateText`
- `downloadModel`
- `verifyModels`
- `renderSubtitle`
- `storeTranslationHistory`
- `reportApplicationStatus`

## Safety Constraints

- Translated subtitles must be displayed only when audio input is valid and required models are ready.
- The system must not display unreliable translations for blank audio or failed transcription results.
- The system must verify local model availability before starting real-time transcription and translation.
- The system should keep audio and model processing local when privacy-preserving local execution is required.

## FSF Specification

```json
{
  "project_layer": {
    "goal": "Build a real-time audio translation subtitle system for AI smart glasses.",
    "scope": [
      "Audio capture from system or microphone input",
      "Audio buffering and segmentation",
      "Local speech transcription",
      "Text translation",
      "Subtitle-style rendering",
      "Translation history management",
      "Model download and verification"
    ],
    "global_constraints": [
      "Translated subtitles must be displayed only when valid audio input and required local models are available.",
      "Blank audio or failed transcription results must not produce misleading subtitles.",
      "The system should preserve user privacy by supporting local transcription and translation."
    ]
  },
  "module_layer": [
    {
      "module_name": "Audio Capture Module",
      "responsibilities": [
        "Capture system audio or microphone audio from the smart glasses device or paired host device.",
        "Start and stop real-time audio recording."
      ],
      "interfaces": [
        "startAudioCapture()",
        "stopAudioCapture()"
      ],
      "dependencies": []
    },
    {
      "module_name": "Audio Segmentation Module",
      "responsibilities": [
        "Buffer audio samples and split continuous audio into transcribable speech segments."
      ],
      "interfaces": [
        "segmentAudioStream()"
      ],
      "dependencies": [
        "Audio Capture Module"
      ]
    },
    {
      "module_name": "Speech Transcription Module",
      "responsibilities": [
        "Convert valid speech segments into source-language text using a local speech recognition model."
      ],
      "interfaces": [
        "transcribeSpeech()"
      ],
      "dependencies": [
        "Audio Segmentation Module",
        "Model Management Module"
      ]
    },
    {
      "module_name": "Translation Module",
      "responsibilities": [
        "Translate transcribed source-language text into the target language using a local translation model."
      ],
      "interfaces": [
        "translateText()"
      ],
      "dependencies": [
        "Speech Transcription Module",
        "Model Management Module"
      ]
    },
    {
      "module_name": "Model Management Module",
      "responsibilities": [
        "Download required transcription and translation models.",
        "Verify whether local model files are available before translation starts."
      ],
      "interfaces": [
        "downloadModel()",
        "verifyModels()"
      ],
      "dependencies": []
    },
    {
      "module_name": "Subtitle Rendering Module",
      "responsibilities": [
        "Render original and translated text as subtitle-style overlay content for smart glasses display."
      ],
      "interfaces": [
        "renderSubtitle()"
      ],
      "dependencies": [
        "Translation Module"
      ]
    },
    {
      "module_name": "Translation History Module",
      "responsibilities": [
        "Store and retrieve translation records for later review."
      ],
      "interfaces": [
        "storeTranslationHistory()"
      ],
      "dependencies": [
        "Translation Module"
      ]
    },
    {
      "module_name": "Application Status Module",
      "responsibilities": [
        "Report recording, model readiness, translation success, and failure status."
      ],
      "interfaces": [
        "reportApplicationStatus()"
      ],
      "dependencies": [
        "Audio Capture Module",
        "Model Management Module",
        "Subtitle Rendering Module"
      ]
    }
  ],
  "scenario_layer": [
    {
      "module": "Subtitle Rendering Module",
      "scenario": "Real-Time Audio Translation Subtitle Display",
      "process": "RealTimeAudioTranslationScenario(audio_stream: AudioStream) res: bool",
      "external_states": [
        "model_status: ModelStatus",
        "audio_segment: AudioSegment",
        "source_text: SourceText",
        "translated_text: TranslatedText",
        "subtitle_state: SubtitleState",
        "history_record: TranslationHistory"
      ],
      "fsf": [
        {
          "test_condition": "Audio input is available, speech content is detected, and transcription and translation models are ready.",
          "defining_condition": "The system segments audio, transcribes speech, translates the recognized text, renders subtitle output, stores translation history, reports successful translation status, and the result is true."
        },
        {
          "test_condition": "Required transcription or translation models are missing or not verified.",
          "defining_condition": "The system does not start unreliable translation, opens or reports model setup status, does not render translated subtitles, and the result is false."
        },
        {
          "test_condition": "Audio input is blank, unavailable, or transcription returns an empty speech result.",
          "defining_condition": "The system displays a safe empty or waiting state, does not produce misleading translated subtitles, does not store unreliable history, and the result is false."
        }
      ]
    }
  ],
  "operation_layer": [
    {
      "module": "Model Management Module",
      "operation": "verifyModels()",
      "process": "verifyModels(model_files: ModelFileList) res: ModelStatus",
      "fsf": [
        {
          "test_condition": "Required transcription and translation model files exist and are readable.",
          "defining_condition": "The operation returns model-ready status."
        },
        {
          "test_condition": "One or more required model files are missing or unreadable.",
          "defining_condition": "The operation returns model-not-ready status and requests model download or setup."
        }
      ]
    },
    {
      "module": "Audio Capture Module",
      "operation": "startAudioCapture()",
      "process": "startAudioCapture(model_status: ModelStatus) res: CaptureStatus",
      "fsf": [
        {
          "test_condition": "Model status is ready and audio input permission is available.",
          "defining_condition": "The operation starts audio capture and returns recording status."
        },
        {
          "test_condition": "Model status is not ready or audio input permission is unavailable.",
          "defining_condition": "The operation does not start recording and returns setup-required or permission-failed status."
        }
      ]
    },
    {
      "module": "Audio Segmentation Module",
      "operation": "segmentAudioStream()",
      "process": "segmentAudioStream(samples: AudioSamples) res: AudioSegment",
      "fsf": [
        {
          "test_condition": "Buffered audio samples contain sufficient non-empty speech content.",
          "defining_condition": "The operation returns a speech segment for transcription."
        },
        {
          "test_condition": "Buffered audio samples are insufficient, silent, or blank.",
          "defining_condition": "The operation returns no transcribable speech segment."
        }
      ]
    },
    {
      "module": "Speech Transcription Module",
      "operation": "transcribeSpeech()",
      "process": "transcribeSpeech(segment: AudioSegment) res: SourceText",
      "fsf": [
        {
          "test_condition": "The audio segment is valid and the speech recognition model is ready.",
          "defining_condition": "The operation returns source-language transcription text."
        },
        {
          "test_condition": "The audio segment is blank or the speech recognition model is unavailable.",
          "defining_condition": "The operation returns no reliable transcription text."
        }
      ]
    },
    {
      "module": "Translation Module",
      "operation": "translateText()",
      "process": "translateText(source_text: SourceText) res: TranslatedText",
      "fsf": [
        {
          "test_condition": "Source text is non-empty and the translation model is ready.",
          "defining_condition": "The operation returns translated target-language text."
        },
        {
          "test_condition": "Source text is empty or the translation model is unavailable.",
          "defining_condition": "The operation returns no translated text."
        }
      ]
    },
    {
      "module": "Subtitle Rendering Module",
      "operation": "renderSubtitle()",
      "process": "renderSubtitle(source_text: SourceText, translated_text: TranslatedText) res: SubtitleState",
      "fsf": [
        {
          "test_condition": "Both source text and translated text are available.",
          "defining_condition": "The operation renders subtitle-style original and translated text on the display."
        },
        {
          "test_condition": "Translated text is unavailable or unreliable.",
          "defining_condition": "The operation keeps the subtitle display in waiting, blank, or safe fallback state."
        }
      ]
    },
    {
      "module": "Translation History Module",
      "operation": "storeTranslationHistory()",
      "process": "storeTranslationHistory(source_text: SourceText, translated_text: TranslatedText) res: HistoryStatus",
      "fsf": [
        {
          "test_condition": "Source and translated text are available and reliable.",
          "defining_condition": "The operation stores the translation pair in history."
        },
        {
          "test_condition": "Source or translated text is unavailable or unreliable.",
          "defining_condition": "The operation does not store an unreliable translation record."
        }
      ]
    }
  ]
}
```
