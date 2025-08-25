import { useState, useEffect } from 'react';
import { Database, RefreshCw, BarChart3, MessageSquare, Users, HardDrive, FileText, Search } from 'lucide-react';
import { api } from '../../lib/api';
import { ConversationStatsResponse } from '../../types/api';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { ErrorMessage } from '../ui/ErrorMessage';
import { formatBytes } from '../../lib/utils';

interface RAGStats {
  total_documents: number;
  total_document_chunks: number;
  total_conversation_chunks: number;
  processed_documents: number;
  failed_documents: number;
  average_chunk_size: number;
}

export function StatisticsPanel() {
  const [stats, setStats] = useState<ConversationStatsResponse | null>(null);
  const [ragStats, setRagStats] = useState<RAGStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const [statsResponse, ragStatsResponse] = await Promise.allSettled([
        api.getConversationStats(),
        fetch('/api/rag/stats').then(res => res.json())
      ]);
      
      if (statsResponse.status === 'fulfilled') {
        setStats(statsResponse.value);
      }
      
      if (ragStatsResponse.status === 'fulfilled') {
        setRagStats(ragStatsResponse.value);
      }
    } catch (err) {
      setError(`Failed to load statistics: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    await loadStats();
    setRefreshing(false);
  };

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-4xl mx-auto p-6 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Statistics</h1>
            <p className="text-gray-600 mt-1">Monitor conversation usage and storage metrics</p>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="btn-secondary flex items-center gap-2"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {error && (
          <ErrorMessage error={error} onDismiss={() => setError(null)} />
        )}

        {/* Overview Cards */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="w-5 h-5 text-blue-600" />
            <h2 className="text-lg font-semibold">Overview</h2>
          </div>
          
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <LoadingSpinner size="sm" />
              <span className="ml-3 text-gray-600">Loading statistics...</span>
            </div>
          ) : stats ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-blue-50 p-4 rounded-lg border border-blue-200">
                <div className="flex items-center gap-2 mb-2">
                  <MessageSquare className="w-5 h-5 text-blue-600" />
                  <span className="font-medium text-blue-800">Total Conversations</span>
                </div>
                <div className="text-3xl font-bold text-blue-900">{stats.total_conversations}</div>
                <div className="text-sm text-blue-600 mt-1">Active chat sessions</div>
              </div>
              
              <div className="bg-green-50 p-4 rounded-lg border border-green-200">
                <div className="flex items-center gap-2 mb-2">
                  <Users className="w-5 h-5 text-green-600" />
                  <span className="font-medium text-green-800">Total Messages</span>
                </div>
                <div className="text-3xl font-bold text-green-900">{stats.total_messages}</div>
                <div className="text-sm text-green-600 mt-1">Messages exchanged</div>
              </div>
              
              <div className="bg-purple-50 p-4 rounded-lg border border-purple-200">
                <div className="flex items-center gap-2 mb-2">
                  <HardDrive className="w-5 h-5 text-purple-600" />
                  <span className="font-medium text-purple-800">Storage Used</span>
                </div>
                <div className="text-3xl font-bold text-purple-900">{formatBytes(stats.total_size_bytes)}</div>
                <div className="text-sm text-purple-600 mt-1">Disk space used</div>
              </div>
              
              <div className="bg-orange-50 p-4 rounded-lg border border-orange-200">
                <div className="flex items-center gap-2 mb-2">
                  <Database className="w-5 h-5 text-orange-600" />
                  <span className="font-medium text-orange-800">Active Sessions</span>
                </div>
                <div className="text-3xl font-bold text-orange-900">{stats.active_sessions_in_memory}</div>
                <div className="text-sm text-orange-600 mt-1">In memory</div>
              </div>
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              Statistics not available
            </div>
          )}
        </div>

        {/* RAG Statistics */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <Search className="w-5 h-5 text-indigo-600" />
            <h2 className="text-lg font-semibold">Knowledge Base</h2>
          </div>
          
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <LoadingSpinner size="sm" />
              <span className="ml-3 text-gray-600">Loading RAG statistics...</span>
            </div>
          ) : ragStats ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-indigo-50 p-4 rounded-lg border border-indigo-200">
                <div className="flex items-center gap-2 mb-2">
                  <FileText className="w-5 h-5 text-indigo-600" />
                  <span className="font-medium text-indigo-800">Documents</span>
                </div>
                <div className="text-3xl font-bold text-indigo-900">{ragStats.total_documents}</div>
                <div className="text-sm text-indigo-600 mt-1">{ragStats.processed_documents} processed</div>
              </div>
              
              <div className="bg-cyan-50 p-4 rounded-lg border border-cyan-200">
                <div className="flex items-center gap-2 mb-2">
                  <Database className="w-5 h-5 text-cyan-600" />
                  <span className="font-medium text-cyan-800">Document Chunks</span>
                </div>
                <div className="text-3xl font-bold text-cyan-900">{ragStats.total_document_chunks}</div>
                <div className="text-sm text-cyan-600 mt-1">Searchable segments</div>
              </div>
              
              <div className="bg-teal-50 p-4 rounded-lg border border-teal-200">
                <div className="flex items-center gap-2 mb-2">
                  <MessageSquare className="w-5 h-5 text-teal-600" />
                  <span className="font-medium text-teal-800">Chat Chunks</span>
                </div>
                <div className="text-3xl font-bold text-teal-900">{ragStats.total_conversation_chunks}</div>
                <div className="text-sm text-teal-600 mt-1">Indexed conversations</div>
              </div>
              
              <div className="bg-emerald-50 p-4 rounded-lg border border-emerald-200">
                <div className="flex items-center gap-2 mb-2">
                  <BarChart3 className="w-5 h-5 text-emerald-600" />
                  <span className="font-medium text-emerald-800">Avg Chunk Size</span>
                </div>
                <div className="text-3xl font-bold text-emerald-900">{Math.round(ragStats.average_chunk_size)}</div>
                <div className="text-sm text-emerald-600 mt-1">tokens per chunk</div>
              </div>
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              RAG statistics not available
            </div>
          )}
        </div>

        {/* Detailed Information */}
        {stats && (
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Database className="w-5 h-5 text-gray-600" />
              <h2 className="text-lg font-semibold">Storage Details</h2>
            </div>
            
            <div className="space-y-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <div className="text-sm text-gray-600 mb-1">Storage Directory</div>
                <div className="font-mono text-sm text-gray-900 break-all">{stats.storage_directory}</div>
              </div>
              
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-gray-50 p-4 rounded-lg">
                  <div className="text-sm text-gray-600 mb-1">Average Messages per Conversation</div>
                  <div className="text-xl font-bold text-gray-900">
                    {stats.total_conversations > 0 ? Math.round(stats.total_messages / stats.total_conversations) : 0}
                  </div>
                </div>
                
                <div className="bg-gray-50 p-4 rounded-lg">
                  <div className="text-sm text-gray-600 mb-1">Average Size per Conversation</div>
                  <div className="text-xl font-bold text-gray-900">
                    {stats.total_conversations > 0 ? formatBytes(Math.round(stats.total_size_bytes / stats.total_conversations)) : '0 B'}
                  </div>
                </div>
                
                <div className="bg-gray-50 p-4 rounded-lg">
                  <div className="text-sm text-gray-600 mb-1">Cache Hit Rate</div>
                  <div className="text-xl font-bold text-gray-900">
                    {stats.total_conversations > 0 ? Math.round((stats.active_sessions_in_memory / stats.total_conversations) * 100) : 0}%
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Future Statistics Placeholder */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="w-5 h-5 text-indigo-600" />
            <h2 className="text-lg font-semibold">Advanced Analytics</h2>
          </div>
          
          <div className="text-center py-12 text-gray-500">
            <BarChart3 className="w-12 h-12 mx-auto mb-4 text-gray-300" />
            <h3 className="text-lg font-medium mb-2">Coming Soon</h3>
            <p className="text-sm">Advanced analytics and usage trends will be available here.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
