import axios, { AxiosInstance, AxiosResponse } from 'axios';
import {
  GenerationRequest,
  GenerationResponse,
  AssistantRequest,
  AssistantResponse,
  HealthResponse,
  StartConversationRequest,
  StartConversationResponse,
  ChatMessageRequest,
  ChatMessageResponse,
  ConversationHistoryResponse,
  ConversationListResponse,
  ConversationStatsResponse,
  RootResponse,
  ModelsResponse,
  RAGContextRequest,
  RAGContextResponse,
} from '../types/api';

export class LLMPlaygroundAPI {
  private client: AxiosInstance;

  constructor(baseURL: string = 'http://localhost:8000') {
    this.client = axios.create({
      baseURL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 120000, // 2 minutes timeout for LLM responses
    });

    // Add response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.data?.error) {
          throw new Error(error.response.data.error);
        }
        throw error;
      }
    );
  }

  async getRoot(): Promise<RootResponse> {
    const response: AxiosResponse<RootResponse> = await this.client.get('/');
    return response.data;
  }

  async getHealth(): Promise<HealthResponse> {
    const response: AxiosResponse<HealthResponse> = await this.client.get('/health');
    return response.data;
  }

  async getModels(): Promise<ModelsResponse> {
    const response: AxiosResponse<ModelsResponse> = await this.client.get('/models');
    return response.data;
  }

  async generateText(request: GenerationRequest): Promise<GenerationResponse> {
    const response: AxiosResponse<GenerationResponse> = await this.client.post('/generate', request);
    return response.data;
  }

  async chatAssistant(request: AssistantRequest): Promise<AssistantResponse> {
    const response: AxiosResponse<AssistantResponse> = await this.client.post('/chat', request);
    return response.data;
  }

  // Session-based conversation endpoints
  async startConversation(request: StartConversationRequest): Promise<StartConversationResponse> {
    const response: AxiosResponse<StartConversationResponse> = await this.client.post('/conversations/start', request);
    return response.data;
  }

  async sendMessage(sessionId: string, request: ChatMessageRequest): Promise<ChatMessageResponse> {
    const response: AxiosResponse<ChatMessageResponse> = await this.client.post(`/conversations/${sessionId}/message`, request);
    return response.data;
  }

  async getConversationHistory(sessionId: string): Promise<ConversationHistoryResponse> {
    const response: AxiosResponse<ConversationHistoryResponse> = await this.client.get(`/conversations/${sessionId}`);
    return response.data;
  }

  async listConversations(): Promise<ConversationListResponse> {
    const response: AxiosResponse<ConversationListResponse> = await this.client.get('/conversations');
    return response.data;
  }

  async deleteConversation(sessionId: string): Promise<{ message: string }> {
    const response: AxiosResponse<{ message: string }> = await this.client.delete(`/conversations/${sessionId}`);
    return response.data;
  }

  async getConversationStats(): Promise<ConversationStatsResponse> {
    const response: AxiosResponse<ConversationStatsResponse> = await this.client.get('/conversations/stats');
    return response.data;
  }

  async getRAGContext(request: RAGContextRequest): Promise<RAGContextResponse> {
    const response: AxiosResponse<RAGContextResponse> = await this.client.post('/rag/context', request);
    return response.data;
  }
}

export const api = new LLMPlaygroundAPI();
