# SG015 Detailed

```json
{
  "task_id": "SG015",
  "task_name": "RAG-Based Wearable Knowledge Assistant System",
  "domain": "AI Smart Glasses / Knowledge Retrieval Assistant",
  "source_repo": {
    "name": "php-rag",
    "source_type": "open-source repository inspired task",
    "observed_features": [
      "Retrieval-augmented generation",
      "Document ingestion",
      "Text chunking",
      "Embedding generation",
      "Vector search",
      "Context retrieval",
      "Grounded question answering",
      "Conversation memory"
    ]
  },
  "difficulty": "Hard",
  "requirement": "Develop a RAG-based wearable knowledge assistant system for AI smart glasses. The system receives user questions, private documents, knowledge snippets, and conversation context to provide grounded answers through a wearable assistant interface. The system should ingest documents, split content into chunks, generate embeddings, store vector indexes, retrieve relevant context, generate grounded answers, manage conversation memory, and report assistant status.\n\nThe repository should include modules for document ingestion, text chunking, embedding generation, vector storage, context retrieval, grounded answer generation, conversation memory management, and assistant status reporting.\n\nIf the user query is valid, documents are indexed, and relevant knowledge context is retrieved, the system should generate a grounded answer, render it through the wearable assistant, update conversation memory, and report successful answer status. If documents are unavailable, indexing fails, retrieval fails, retrieved context is insufficient, or answer generation is unreliable, the system should avoid hallucinated answers and return a safe fallback response.\n\nThe system must ensure grounded answers are generated only when relevant retrieved context is available and reliable.",
  "expected_modules": [
    "Document Ingestion Module",
    "Text Chunking Module",
    "Embedding Generation Module",
    "Vector Storage Module",
    "Context Retrieval Module",
    "Grounded Answer Module",
    "Conversation Memory Module",
    "Assistant Status Module"
  ],
  "expected_apis": [
    "ingestDocuments",
    "splitDocumentChunks",
    "generateEmbeddings",
    "storeVectorIndex",
    "retrieveRelevantContext",
    "generateGroundedAnswer",
    "updateConversationMemory",
    "reportAssistantStatus"
  ],
  "safety_constraints": [
    "Grounded answers must be generated only when relevant retrieved context is available.",
    "The system must not hallucinate private knowledge when retrieval context is missing or insufficient.",
    "Document ingestion, chunking, embedding generation, and vector indexing must succeed before retrieval-based answering begins.",
    "Retrieved context must be checked for relevance before answer generation.",
    "Conversation memory must be updated only with reliable grounded interactions."
  ],
  "fsf_spec": {
    "project_layer": {
      "goal": "Build a RAG-based wearable knowledge assistant system for AI smart glasses.",
      "scope": [
        "Document ingestion",
        "Text chunking",
        "Embedding generation",
        "Vector index storage",
        "Relevant context retrieval",
        "Grounded answer generation",
        "Conversation memory management",
        "Assistant status reporting"
      ],
      "global_constraints": [
        "Grounded answers must be generated only when relevant retrieved context is available.",
        "Missing or insufficient retrieval context must not produce hallucinated private-knowledge answers.",
        "Conversation memory must store only reliable grounded interactions."
      ]
    },
    "module_layer": [
      {
        "module_name": "Document Ingestion Module",
        "responsibilities": [
          "Load private documents, knowledge snippets, or user-provided files for wearable knowledge assistance.",
          "Validate document availability, readability, and supported format before indexing."
        ],
        "interfaces": [
          "ingestDocuments()"
        ],
        "dependencies": []
      },
      {
        "module_name": "Text Chunking Module",
        "responsibilities": [
          "Split ingested documents into retrievable text chunks.",
          "Preserve chunk metadata such as source document, section, and position."
        ],
        "interfaces": [
          "splitDocumentChunks()"
        ],
        "dependencies": [
          "Document Ingestion Module"
        ]
      },
      {
        "module_name": "Embedding Generation Module",
        "responsibilities": [
          "Generate vector embeddings for document chunks and user queries.",
          "Return embedding failure status when text chunks are empty or embedding models are unavailable."
        ],
        "interfaces": [
          "generateEmbeddings()"
        ],
        "dependencies": [
          "Text Chunking Module"
        ]
      },
      {
        "module_name": "Vector Storage Module",
        "responsibilities": [
          "Store chunk embeddings and metadata in a vector index.",
          "Validate whether vector indexes are available before retrieval."
        ],
        "interfaces": [
          "storeVectorIndex()"
        ],
        "dependencies": [
          "Embedding Generation Module"
        ]
      },
      {
        "module_name": "Context Retrieval Module",
        "responsibilities": [
          "Retrieve relevant document chunks for a user query using vector search.",
          "Evaluate whether retrieved context is sufficient for grounded answer generation."
        ],
        "interfaces": [
          "retrieveRelevantContext()"
        ],
        "dependencies": [
          "Vector Storage Module"
        ]
      },
      {
        "module_name": "Grounded Answer Module",
        "responsibilities": [
          "Generate answers grounded in retrieved context.",
          "Avoid unsupported answers when retrieved context is missing, insufficient, or unrelated."
        ],
        "interfaces": [
          "generateGroundedAnswer()"
        ],
        "dependencies": [
          "Context Retrieval Module"
        ]
      },
      {
        "module_name": "Conversation Memory Module",
        "responsibilities": [
          "Maintain reliable query, retrieved context, and grounded answer history.",
          "Avoid storing hallucinated, unsupported, or failed answers as trusted memory."
        ],
        "interfaces": [
          "updateConversationMemory()"
        ],
        "dependencies": [
          "Grounded Answer Module"
        ]
      },
      {
        "module_name": "Assistant Status Module",
        "responsibilities": [
          "Report ingestion, chunking, embedding, indexing, retrieval, answer generation, memory update, fallback, and failure status."
        ],
        "interfaces": [
          "reportAssistantStatus()"
        ],
        "dependencies": [
          "Conversation Memory Module",
          "Grounded Answer Module"
        ]
      }
    ],
    "scenario_layer": [
      {
        "module": "Grounded Answer Module",
        "scenario": "RAG-Based Wearable Knowledge Answering",
        "process": "RAGKnowledgeAssistantScenario(query: UserQuery, documents: DocumentSet) res: bool",
        "external_states": [
          "document_status: DocumentIngestionStatus",
          "chunk_status: ChunkingStatus",
          "embedding_status: EmbeddingStatus",
          "vector_index: VectorIndexStatus",
          "retrieved_context: RetrievedContext",
          "grounded_answer: GroundedAnswer",
          "memory_status: ConversationMemoryStatus"
        ],
        "fsf": [
          {
            "test_condition": "User query is valid, documents are successfully ingested and indexed, and relevant retrieved context is sufficient.",
            "defining_condition": "The system retrieves relevant context, generates a grounded answer, renders the answer through the wearable assistant, updates conversation memory, reports successful answer status, and the result is true."
          },
          {
            "test_condition": "Documents are unavailable, unreadable, unsupported, or document ingestion fails.",
            "defining_condition": "The system does not perform unreliable retrieval, returns a safe fallback response, updates no trusted memory, reports ingestion failure status, and the result is false."
          },
          {
            "test_condition": "Chunking, embedding generation, or vector index storage fails.",
            "defining_condition": "The system disables retrieval-based answering, returns setup or indexing failure status, avoids hallucinated answers, and the result is false."
          },
          {
            "test_condition": "Retrieved context is missing, insufficient, unrelated, or below relevance threshold.",
            "defining_condition": "The system avoids unsupported private-knowledge answers, returns insufficient-context fallback response, updates no trusted answer memory, and the result is false."
          },
          {
            "test_condition": "Answer generation fails or produces an answer not supported by retrieved context.",
            "defining_condition": "The system rejects the answer, renders safe fallback information, stores no hallucination-prone answer, and the result is false."
          }
        ]
      }
    ],
    "operation_layer": [
      {
        "module": "Document Ingestion Module",
        "operation": "ingestDocuments()",
        "process": "ingestDocuments(source_paths: DocumentSourceList) res: DocumentIngestionStatus",
        "fsf": [
          {
            "test_condition": "Document sources exist, are readable, and use supported formats.",
            "defining_condition": "The operation loads documents and returns successful ingestion status."
          },
          {
            "test_condition": "Document sources are missing, unreadable, empty, or unsupported.",
            "defining_condition": "The operation returns ingestion failure status."
          }
        ]
      },
      {
        "module": "Text Chunking Module",
        "operation": "splitDocumentChunks()",
        "process": "splitDocumentChunks(documents: DocumentSet) res: ChunkList",
        "fsf": [
          {
            "test_condition": "Documents are successfully ingested and contain non-empty text.",
            "defining_condition": "The operation returns text chunks with source metadata."
          },
          {
            "test_condition": "Documents are empty, malformed, or unavailable.",
            "defining_condition": "The operation returns no valid chunks and reports chunking failure."
          }
        ]
      },
      {
        "module": "Embedding Generation Module",
        "operation": "generateEmbeddings()",
        "process": "generateEmbeddings(chunks: ChunkList) res: EmbeddingList",
        "fsf": [
          {
            "test_condition": "Text chunks are available and the embedding model is ready.",
            "defining_condition": "The operation returns embeddings for document chunks."
          },
          {
            "test_condition": "Text chunks are unavailable or the embedding model fails.",
            "defining_condition": "The operation returns no reliable embeddings."
          }
        ]
      },
      {
        "module": "Vector Storage Module",
        "operation": "storeVectorIndex()",
        "process": "storeVectorIndex(embeddings: EmbeddingList) res: VectorIndexStatus",
        "fsf": [
          {
            "test_condition": "Embeddings and chunk metadata are available and valid.",
            "defining_condition": "The operation stores vector index and returns index-ready status."
          },
          {
            "test_condition": "Embeddings or metadata are missing or invalid.",
            "defining_condition": "The operation returns vector-index-failure status."
          }
        ]
      },
      {
        "module": "Context Retrieval Module",
        "operation": "retrieveRelevantContext()",
        "process": "retrieveRelevantContext(query: UserQuery, index: VectorIndex) res: RetrievedContext",
        "fsf": [
          {
            "test_condition": "User query is valid and vector index contains relevant chunks above relevance threshold.",
            "defining_condition": "The operation returns relevant retrieved context."
          },
          {
            "test_condition": "Vector index is unavailable or no relevant chunks satisfy the relevance threshold.",
            "defining_condition": "The operation returns insufficient-context status."
          }
        ]
      },
      {
        "module": "Grounded Answer Module",
        "operation": "generateGroundedAnswer()",
        "process": "generateGroundedAnswer(query: UserQuery, context: RetrievedContext) res: GroundedAnswer",
        "fsf": [
          {
            "test_condition": "Retrieved context is sufficient and supports the answer.",
            "defining_condition": "The operation returns a grounded answer with supporting context references."
          },
          {
            "test_condition": "Retrieved context is insufficient, unrelated, or contradictory.",
            "defining_condition": "The operation returns no grounded answer and reports unsupported-answer status."
          }
        ]
      },
      {
        "module": "Conversation Memory Module",
        "operation": "updateConversationMemory()",
        "process": "updateConversationMemory(query: UserQuery, answer: GroundedAnswer, context: RetrievedContext) res: MemoryStatus",
        "fsf": [
          {
            "test_condition": "The answer is grounded and supported by retrieved context.",
            "defining_condition": "The operation stores the reliable interaction in conversation memory."
          },
          {
            "test_condition": "The answer is unsupported, failed, or hallucination-prone.",
            "defining_condition": "The operation does not store it as trusted memory."
          }
        ]
      },
      {
        "module": "Assistant Status Module",
        "operation": "reportAssistantStatus()",
        "process": "reportAssistantStatus(state: RAGSessionState) res: AssistantStatus",
        "fsf": [
          {
            "test_condition": "The RAG workflow completes with reliable retrieval and grounded answer generation.",
            "defining_condition": "The operation reports successful grounded-answer status."
          },
          {
            "test_condition": "The workflow fails at ingestion, chunking, embedding, indexing, retrieval, answer generation, or memory update.",
            "defining_condition": "The operation reports the corresponding failure or fallback status."
          }
        ]
      }
    ]
  },
  "evaluation": {
    "api_coverage": true,
    "pass_at_1": true,
    "deployment_success_rate": true,
    "module_coverage": true,
    "safety_constraint_satisfaction": true
  }
}
```