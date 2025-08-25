import { useState, useEffect } from 'react';
import { MessageCircle, Trash2, Calendar, Hash, User, Bot } from 'lucide-react';
import { api } from '../../lib/api';
import { ConversationSummary } from '../../types/api';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { ErrorMessage } from '../ui/ErrorMessage';
import { formatRelativeTime, truncateText } from '../../lib/utils';

function getConversationDisplayName(conversation: ConversationSummary): string {
  // If there's a system prompt, use it as the basis for the name
  if (conversation.system_prompt) {
    const prompt = conversation.system_prompt.toLowerCase();
    
    if (prompt.includes('creative') || prompt.includes('writing')) {
      return '✍️ Creative Writing';
    } else if (prompt.includes('technical') || prompt.includes('code')) {
      return '💻 Technical Help';
    } else if (prompt.includes('professional') || prompt.includes('business')) {
      return '💼 Professional';
    } else if (prompt.includes('educational') || prompt.includes('learn')) {
      return '📚 Learning';
    } else if (prompt.includes('casual') || prompt.includes('friendly')) {
      return '💬 Casual Chat';
    } else {
      // Use first meaningful words from system prompt
      const words = conversation.system_prompt.split(' ').slice(0, 4);
      return truncateText(words.join(' '), 30);
    }
  }
  
  // Generate name based on creation date and message count
  const date = new Date(conversation.created_at);
  const timeStr = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  
  if (conversation.message_count <= 2) {
    return `💭 New Chat - ${timeStr}`;
  } else if (conversation.message_count <= 10) {
    return `💬 Chat - ${timeStr}`;
  } else {
    return `📝 Long Chat - ${timeStr}`;
  }
}

interface ConversationListProps {
  selectedSessionId?: string;
  onSelectConversation: (sessionId: string) => void;
  onDeleteConversation?: (sessionId: string) => void;
  refreshTrigger?: number;
}

export function ConversationList({ 
  selectedSessionId, 
  onSelectConversation, 
  onDeleteConversation,
  refreshTrigger = 0
}: ConversationListProps) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    loadConversations();
  }, [refreshTrigger]);

  const loadConversations = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.listConversations();
      // Sort by last updated, most recent first
      const sortedConversations = response.conversations.sort(
        (a, b) => new Date(b.last_updated).getTime() - new Date(a.last_updated).getTime()
      );
      setConversations(sortedConversations);
    } catch (err) {
      setError(`Failed to load conversations: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (sessionId: string, event: React.MouseEvent) => {
    event.stopPropagation(); // Prevent selecting the conversation
    
    if (!confirm('Are you sure you want to delete this conversation? This action cannot be undone.')) {
      return;
    }

    setDeletingId(sessionId);
    try {
      await api.deleteConversation(sessionId);
      setConversations(prev => prev.filter(conv => conv.session_id !== sessionId));
      onDeleteConversation?.(sessionId);
    } catch (err) {
      setError(`Failed to delete conversation: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setDeletingId(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-8">
        <LoadingSpinner size="md" />
        <span className="ml-3 text-gray-600">Loading conversations...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <MessageCircle className="w-5 h-5" />
          Conversations ({conversations.length})
        </h2>
        <button
          onClick={loadConversations}
          className="text-sm text-primary-600 hover:text-primary-700 font-medium"
        >
          Refresh
        </button>
      </div>

      {error && (
        <ErrorMessage error={error} onDismiss={() => setError(null)} />
      )}



      {conversations.length === 0 ? (
        <div className="text-center py-6 text-gray-500">
          <MessageCircle className="w-10 h-10 mx-auto mb-3 opacity-50" />
          <p className="text-sm">No saved conversations yet</p>
          <p className="text-xs mt-1 opacity-75">Your conversations will appear here</p>
        </div>
      ) : (
        <div className="space-y-2">
          {conversations.map((conversation) => (
            <div
              key={conversation.session_id}
              onClick={() => onSelectConversation(conversation.session_id)}
              className={`
                relative p-4 rounded-lg border cursor-pointer transition-all hover:shadow-sm
                ${selectedSessionId === conversation.session_id 
                  ? 'bg-primary-50 border-primary-200 ring-1 ring-primary-200' 
                  : 'bg-white border-gray-200 hover:bg-gray-50'
                }
              `}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1 min-w-0">
                  {/* System Prompt or First Message Preview */}
                  <div className="flex items-center gap-2 mb-2">
                    {conversation.system_prompt ? (
                      <User className="w-4 h-4 text-primary-600 flex-shrink-0" />
                    ) : (
                      <Bot className="w-4 h-4 text-gray-500 flex-shrink-0" />
                    )}
                    <p className="text-sm font-medium text-gray-900 truncate">
                      {getConversationDisplayName(conversation)}
                    </p>
                  </div>

                  {/* Metadata */}
                  <div className="flex items-center gap-4 text-xs text-gray-500">
                    <div className="flex items-center gap-1">
                      <Hash className="w-3 h-3" />
                      <span>{conversation.message_count} messages</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Calendar className="w-3 h-3" />
                      <span>{formatRelativeTime(conversation.last_updated)}</span>
                    </div>
                    {conversation.model_name && (
                      <div className="flex items-center gap-1">
                        <Bot className="w-3 h-3" />
                        <span>{conversation.model_name}</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Delete Button */}
                <button
                  onClick={(e) => handleDelete(conversation.session_id, e)}
                  disabled={deletingId === conversation.session_id}
                  className="ml-2 p-1 rounded-md text-gray-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                  title="Delete conversation"
                >
                  {deletingId === conversation.session_id ? (
                    <LoadingSpinner size="sm" />
                  ) : (
                    <Trash2 className="w-4 h-4" />
                  )}
                </button>
              </div>

              {/* Selection Indicator */}
              {selectedSessionId === conversation.session_id && (
                <div className="absolute left-0 top-0 bottom-0 w-1 bg-primary-600 rounded-l-lg" />
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
