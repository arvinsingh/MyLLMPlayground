// API Types matching the backend schemas

export enum InferenceBackend {
  TRANSFORMERS = "transformers",
  LLAMA_CPP = "llama_cpp",
  VLLM = "vllm",
  OLLAMA = "ollama",
}

export interface Message {
  role: string;
  content: string;
  timestamp?: string;
}

export interface GenerationParameters {
  temperature?: number;
  top_p?: number;
  top_k?: number;
  max_tokens?: number;
  repetition_penalty?: number;
  stop_sequences?: string[];
}

export interface GenerationRequest {
  prompt: string;
  parameters?: GenerationParameters;
}

export interface GenerationResponse {
  generated_text: string;
  prompt: string;
  parameters_used: GenerationParameters;
  backend: InferenceBackend;
  model_name: string;
  metadata: Record<string, any>;
}

export interface AssistantRequest {
  messages: Message[];
  system_prompt?: string;
  parameters?: GenerationParameters;
}

export interface AssistantResponse {
  message: Message;
  conversation: Message[];
  parameters_used: GenerationParameters;
  backend: InferenceBackend;
  model_name: string;
  metadata: Record<string, any>;
}

export interface HealthResponse {
  status: string;
  backend: InferenceBackend;
  model_name: string;
  model_loaded: boolean;
}

export interface StartConversationRequest {
  system_prompt?: string;
  parameters?: GenerationParameters;
}

export interface StartConversationResponse {
  session_id: string;
  system_prompt?: string;
  created_at: string;
}

export interface ChatMessageRequest {
  message: string;
  parameters?: GenerationParameters;
}

export interface ChatMessageResponse {
  session_id: string;
  assistant_message: Message;
  conversation_length: number;
  parameters_used: GenerationParameters;
  backend: InferenceBackend;
  model_name: string;
  metadata: Record<string, any>;
}

export interface ConversationSummary {
  session_id: string;
  created_at: string;
  last_updated: string;
  message_count: number;
  system_prompt?: string;
  model_name?: string;
  backend?: InferenceBackend;
}

export interface ConversationHistoryResponse {
  session_id: string;
  messages: Message[];
  metadata: ConversationSummary;
}

export interface ConversationListResponse {
  conversations: ConversationSummary[];
  total_count: number;
}

export interface ConversationStatsResponse {
  total_conversations: number;
  total_messages: number;
  total_size_bytes: number;
  active_sessions_in_memory: number;
  storage_directory: string;
}

export interface ErrorResponse {
  error: string;
  details?: string;
}

export interface RootResponse {
  name: string;
  version: string;
  description: string;
  conversation_enabled: boolean;
  endpoints: Record<string, string>;
}

export interface ModelsResponse {
  active_model: string;
  models: Record<string, {
    name: string;
    backend: string;
    template: string;
  }>;
  current_status: HealthResponse;
}

// RAG-related types
export interface RAGContextRequest {
  query: string;
  max_context_length?: number;
  include_sources?: boolean;
}

export interface RAGContext {
  context: string;
  sources: SearchResult[];
  total_tokens: number;
  truncated: boolean;
}

export interface RAGContextResponse {
  rag_context: RAGContext;
  search_response: SearchResponse;
}

export interface SearchResult {
  chunk_id: number;
  chunk_type: 'document' | 'conversation';
  content: string;
  similarity_score: number;
  metadata?: Record<string, any>;
  source_info: Record<string, any>;
  highlighted_content?: string;
  context_before?: string;
  context_after?: string;
}

export interface SearchResponse {
  results: SearchResult[];
  query: string;
  total_results: number;
  search_time_ms: number;
  embedding_time_ms?: number;
  retrieval_time_ms?: number;
}
