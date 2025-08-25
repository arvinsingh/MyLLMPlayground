import { useState, useEffect, useRef } from 'react';
import { MessageBubble } from './MessageBubble';
import { MessageInput } from './MessageInput';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { ErrorMessage } from '../ui/ErrorMessage';
import { SystemPromptModal } from './SystemPromptModal';
import { api } from '../../lib/api';
import { Message, GenerationParameters, StartConversationRequest, ConversationSummary, RAGContextRequest } from '../../types/api';

interface ChatInterfaceProps {
  sessionId?: string;
  onSessionCreated?: (sessionId: string) => void;
}

export function ChatInterface({ sessionId, onSessionCreated }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(sessionId || null);
  const [conversationMetadata, setConversationMetadata] = useState<ConversationSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [initializing, setInitializing] = useState(false);
  const [showSystemPromptModal, setShowSystemPromptModal] = useState(false);
  const [lastLoadedSessionId, setLastLoadedSessionId] = useState<string | null>(null);
  const [smartModeEnabled, setSmartModeEnabled] = useState(false); // RAG-enhanced mode
  const [messageContexts, setMessageContexts] = useState<Map<number, string>>(new Map());
  const [selectedContextIndex, setSelectedContextIndex] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Load conversation history if sessionId is provided (but not for 'default')
  useEffect(() => {
    if (sessionId && sessionId !== 'default') {
      // Check if we need to load this session
      if (sessionId !== currentSessionId || sessionId !== lastLoadedSessionId) {
        setShowSystemPromptModal(false);
        setSelectedContextIndex(null);
        setMessageContexts(new Map());
        loadConversationHistory(sessionId);
      }
    }
  }, [sessionId, currentSessionId, lastLoadedSessionId]);

  // Show system prompt modal for default conversation or new conversations
  useEffect(() => {
    if ((sessionId === 'default' || (!sessionId && !currentSessionId)) && 
        messages.length === 0 && !loading && !initializing) {
      setShowSystemPromptModal(true);
    }
  }, [sessionId, currentSessionId, messages.length, loading, initializing]);

  const loadConversationHistory = async (id: string) => {
    setInitializing(true);
    setError(null);
    try {
      const response = await api.getConversationHistory(id);
      setMessages(response.messages);
      setConversationMetadata(response.metadata);
      setCurrentSessionId(id);
      setLastLoadedSessionId(id); // Track what we just loaded
    } catch (err) {
      setError(`Failed to load conversation: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setInitializing(false);
    }
  };

  const createNewSession = async (systemPrompt?: string): Promise<string> => {
    const request: StartConversationRequest = {
      system_prompt: systemPrompt,
    };
    
    const response = await api.startConversation(request);
    return response.session_id;
  };

  const startNewConversationWithSystemPrompt = async (systemPrompt: string) => {
    setInitializing(true);
    setError(null);
    
    setSelectedContextIndex(null);
    setMessageContexts(new Map());
    
    try {
      const sessionId = await createNewSession(systemPrompt);
      setCurrentSessionId(sessionId);
      setLastLoadedSessionId(sessionId);
      onSessionCreated?.(sessionId);
      
      // Create temporary metadata for new conversation
      setConversationMetadata({
        session_id: sessionId,
        created_at: new Date().toISOString(),
        last_updated: new Date().toISOString(),
        message_count: 0,
        system_prompt: systemPrompt,
      });
      
      // Initialize with empty messages
      setMessages([]);
    } catch (err) {
      setError(`Failed to start conversation: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setInitializing(false);
    }
  };

  const handleSystemPromptConfirm = (systemPrompt: string) => {
    setShowSystemPromptModal(false);
    startNewConversationWithSystemPrompt(systemPrompt);
  };

  const getRAGContext = async (query: string): Promise<string | null> => {
    try {
      const ragRequest: RAGContextRequest = {
        query,
        max_context_length: 2000,
        include_sources: true,
      };
      
      const response = await api.getRAGContext(ragRequest);
      
      if (response.rag_context.sources.length > 0) {
        // Format context with sources
        const sourcesSummary = response.rag_context.sources
          .slice(0, 3) // Take top 3 sources
          .map(source => {
            const sourceType = source.chunk_type === 'document' ? 'Document' : 'Previous conversation';
            const sourceName = source.source_info.filename || source.source_info.session_id || 'Unknown';
            return `${sourceType}: ${sourceName}`;
          })
          .join(', ');
        
        return `Based on relevant information found in: ${sourcesSummary}\n\n${response.rag_context.context}`;
      }
      
      return null;
    } catch (err) {
      console.error('Failed to get RAG context:', err);
      return null;
    }
  };

  // Reset to default state when switching to default
  useEffect(() => {
    if (sessionId === 'default' && currentSessionId !== null) {
      setCurrentSessionId(null);
      setMessages([]);
      setConversationMetadata(null);
      setLastLoadedSessionId(null);
      setSelectedContextIndex(null);
      setMessageContexts(new Map());
      setShowSystemPromptModal(true);
    }
  }, [sessionId, currentSessionId]);

  const handleSendMessage = async (messageContent: string, parameters?: GenerationParameters) => {
    setLoading(true);
    setError(null);
    // Clear previous context selection

    try {
      let sessionToUse = currentSessionId;

      // If no session exists, we shouldn't reach here (system prompt modal should handle this)
      if (!sessionToUse) {
        throw new Error('No active session. Please start a new conversation.');
      }

      // Get RAG context if smart mode is enabled
      let enhancedMessage = messageContent;
      let contextInfo: string | null = null;
      
      if (smartModeEnabled) {
        contextInfo = await getRAGContext(messageContent);
        if (contextInfo) {
          enhancedMessage = `Context: ${contextInfo}\n\nUser Question: ${messageContent}`;
        }
      }

      // Add user message immediately (show original message, not enhanced)
      const userMessage: Message = { role: 'user', content: messageContent };
      setMessages(prev => [...prev, userMessage]);

      // Send enhanced message to backend
      const response = await api.sendMessage(sessionToUse, {
        message: enhancedMessage,
        parameters,
      });

      // Add assistant response and store context if available
      setMessages(prev => {
        const newMessages = [...prev, response.assistant_message];
        
        if (contextInfo) {
          const assistantMessageIndex = newMessages.length - 1;
          setMessageContexts(prevContexts => {
            const newContexts = new Map(prevContexts);
            newContexts.set(assistantMessageIndex, contextInfo);
            return newContexts;
          });
        }
        
        return newMessages;
      });

    } catch (err) {
      setError(`Failed to send message: ${err instanceof Error ? err.message : 'Unknown error'}`);
      // Remove the user message that was added optimistically
      setMessages(prev => prev.slice(0, -1));
    } finally {
      setLoading(false);
    }
  };

  if (initializing) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
        <span className="ml-3 text-gray-600">Loading conversation...</span>
      </div>
    );
  }

  return (
    <div className="flex h-full">
      {/* Main Chat Area */}
      <div className="flex-1 chat-interface">
        {error && (
          <div className="flex-shrink-0">
            <ErrorMessage error={error} onDismiss={() => setError(null)} />
          </div>
        )}

        {/* Messages Area */}
        <div className="chat-messages">
        {messages.length === 0 && !currentSessionId && (
          <div className="text-center text-gray-500 py-8">
            <p className="text-lg">Welcome to LLM Playground</p>
            <p className="text-sm mt-2">Select a system prompt to start your conversation with the AI assistant</p>
          </div>
        )}

        {/* System Prompt Display */}
        {conversationMetadata?.system_prompt && (
          <div className="system-prompt-display">
            <div className="system-prompt-header">
              <span className="system-prompt-icon">⚙️</span>
              <span className="system-prompt-title">System Prompt</span>
            </div>
            <div className="system-prompt-content">
              {conversationMetadata.system_prompt}
            </div>
          </div>
        )}

        {/* Regular Messages */}
        {messages.map((message, index) => (
          <div key={index} className="flex items-start gap-2">
            <div className="flex-1">
              <MessageBubble
                message={message}
                timestamp={message.timestamp}
              />
            </div>
            {/* Context Button for Assistant Messages with Context */}
            {message.role === 'assistant' && messageContexts.has(index) && (
              <button
                onClick={() => setSelectedContextIndex(index)}
                className="mt-2 px-2 py-1 text-xs bg-blue-100 text-blue-700 rounded hover:bg-blue-200 transition-colors"
                title="View context used for this response"
              >
                📄 Context
              </button>
            )}
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-gray-600 text-white flex items-center justify-center flex-shrink-0">
              <LoadingSpinner size="sm" className="border-white border-t-white/30" />
            </div>
            <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 mr-8">
              <div className="text-gray-500">
                <div>AI is thinking...</div>
                <div className="text-xs mt-1 opacity-75">This may take up to 2 minutes for complex responses</div>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

        {/* Message Input */}
        <div className="chat-input">
          <MessageInput
            onSendMessage={handleSendMessage}
            loading={loading}
            disabled={loading || !currentSessionId}
            placeholder={
              !currentSessionId 
                ? "Select a system prompt above to begin chatting..." 
                : smartModeEnabled 
                  ? "Ask anything - Semantic Search will enhance your response with relevant context..."
                  : "Type your message..."
            }
          />
        </div>

        {/* Semantic Search Toggle */}
        <div className="mx-4 mb-4 px-4 py-4 bg-gray-50 border border-gray-200 rounded-lg">
          <div className="flex justify-center">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={smartModeEnabled}
                onChange={(e) => setSmartModeEnabled(e.target.checked)}
                className="w-4 h-4"
              />
              <span className="text-gray-700">
                <span className="font-bold">Semantic Search</span> <span className="text-gray-500">(enhance with context)</span>
              </span>
            </label>
          </div>
        </div>

        {/* System Prompt Modal*/}
        {messages.length === 0 && !currentSessionId && (
          <SystemPromptModal
            isOpen={showSystemPromptModal}
            onClose={() => setShowSystemPromptModal(false)}
            onConfirm={handleSystemPromptConfirm}
          />
        )}
      </div>

      {/* RAG Context Sidebar */}
      {selectedContextIndex !== null && messageContexts.has(selectedContextIndex) && (
        <div className="w-80 border-l border-gray-200 bg-gray-50 flex flex-col h-full">
          {/* Sidebar Header */}
          <div className="flex items-center justify-between p-4 border-b border-gray-200 bg-white">
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 bg-blue-500 rounded-full"></div>
              <span className="font-medium text-gray-900">Message Context</span>
            </div>
            <button
              onClick={() => setSelectedContextIndex(null)}
              className="text-gray-400 hover:text-gray-600 transition-colors"
              aria-label="Close context"
            >
              X
            </button>
          </div>
          
          {/* Sidebar Content */}
          <div className="flex-1 overflow-y-auto p-4">
            <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">
              {messageContexts.get(selectedContextIndex)}
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

