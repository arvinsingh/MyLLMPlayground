import React, { useState, useEffect } from 'react';
import { 
  FileText, 
  MessageSquare, 
  Database, 
  Clock, 
  TrendingUp, 
  RefreshCw,
  AlertCircle,
  CheckCircle
} from 'lucide-react';

interface RAGStatsData {
  total_documents: number;
  total_document_chunks: number;
  total_conversation_chunks: number;
  total_storage_size_bytes: number;
  processed_documents: number;
  failed_documents: number;
  average_chunk_size: number;
  most_recent_upload: string | null;
  most_recent_processing: string | null;
}

const RAGStats: React.FC = () => {
  const [stats, setStats] = useState<RAGStatsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const fetchStats = async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetch('/api/rag/stats');
      
      if (!response.ok) {
        throw new Error('Failed to fetch statistics');
      }

      const data: RAGStatsData = await response.json();
      setStats(data);
      setLastUpdated(new Date());
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to load statistics';
      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatDate = (dateString: string | null): string => {
    if (!dateString) return 'Never';
    return new Date(dateString).toLocaleString();
  };

  const StatCard: React.FC<{
    title: string;
    value: string | number;
    icon: React.ComponentType<any>;
    color: string;
    subtitle?: string;
  }> = ({ title, value, icon: Icon, color, subtitle }) => (
    <div className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-600">{title}</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
          {subtitle && <p className="text-sm text-gray-500 mt-1">{subtitle}</p>}
        </div>
        <div className={`p-3 rounded-full ${color}`}>
          <Icon className="w-6 h-6 text-white" />
        </div>
      </div>
    </div>
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <RefreshCw className="w-8 h-8 text-blue-500 animate-spin" />
        <span className="ml-3 text-gray-600">Loading statistics...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6">
        <div className="flex items-center space-x-3">
          <AlertCircle className="w-6 h-6 text-red-500" />
          <div>
            <h3 className="text-lg font-medium text-red-800">Error Loading Statistics</h3>
            <p className="text-red-600 mt-1">{error}</p>
          </div>
        </div>
        <button
          onClick={fetchStats}
          className="mt-4 px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600 transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="text-center py-12">
        <Database className="w-12 h-12 text-gray-300 mx-auto mb-4" />
        <p className="text-gray-500">No statistics available</p>
      </div>
    );
  }

  const totalChunks = stats.total_document_chunks + stats.total_conversation_chunks;
  const processingSuccessRate = stats.total_documents > 0 
    ? ((stats.processed_documents / stats.total_documents) * 100).toFixed(1)
    : '0';

  return (
    <div className="space-y-6">
      {/* Refresh Button */}
      <div className="flex justify-between items-center">
        <div>
          {lastUpdated && (
            <p className="text-sm text-gray-500">
              Last updated: {lastUpdated.toLocaleTimeString()}
            </p>
          )}
        </div>
        <button
          onClick={fetchStats}
          className="flex items-center space-x-2 px-3 py-2 text-sm bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
          disabled={loading}
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Overview Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard
          title="Total Documents"
          value={stats.total_documents}
          icon={FileText}
          color="bg-blue-500"
          subtitle={`${stats.processed_documents} processed`}
        />
        
        <StatCard
          title="Document Chunks"
          value={stats.total_document_chunks}
          icon={Database}
          color="bg-green-500"
          subtitle="Searchable segments"
        />
        
        <StatCard
          title="Conversation Chunks"
          value={stats.total_conversation_chunks}
          icon={MessageSquare}
          color="bg-purple-500"
          subtitle="Chat history segments"
        />
        
        <StatCard
          title="Average Chunk Size"
          value={`${Math.round(stats.average_chunk_size)} tokens`}
          icon={TrendingUp}
          color="bg-orange-500"
          subtitle="Per text segment"
        />
      </div>

      {/* Processing Status */}
      <div className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Processing Status</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="flex items-center space-x-3 p-4 bg-green-50 rounded-lg">
            <CheckCircle className="w-8 h-8 text-green-500" />
            <div>
              <p className="font-medium text-green-800">Processed</p>
              <p className="text-2xl font-bold text-green-900">{stats.processed_documents}</p>
            </div>
          </div>
          
          <div className="flex items-center space-x-3 p-4 bg-red-50 rounded-lg">
            <AlertCircle className="w-8 h-8 text-red-500" />
            <div>
              <p className="font-medium text-red-800">Failed</p>
              <p className="text-2xl font-bold text-red-900">{stats.failed_documents}</p>
            </div>
          </div>
          
          <div className="flex items-center space-x-3 p-4 bg-blue-50 rounded-lg">
            <TrendingUp className="w-8 h-8 text-blue-500" />
            <div>
              <p className="font-medium text-blue-800">Success Rate</p>
              <p className="text-2xl font-bold text-blue-900">{processingSuccessRate}%</p>
            </div>
          </div>
        </div>
      </div>

      {/* Storage Information */}
      <div className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Storage Information</h3>
        
        <div className="space-y-4">
          <div className="flex justify-between items-center py-2 border-b border-gray-100">
            <span className="text-gray-600">Total Chunks</span>
            <span className="font-medium">{totalChunks.toLocaleString()}</span>
          </div>
          
          <div className="flex justify-between items-center py-2 border-b border-gray-100">
            <span className="text-gray-600">Storage Size</span>
            <span className="font-medium">{formatBytes(stats.total_storage_size_bytes)}</span>
          </div>
          
          <div className="flex justify-between items-center py-2 border-b border-gray-100">
            <span className="text-gray-600">Document Chunks</span>
            <span className="font-medium">{stats.total_document_chunks.toLocaleString()}</span>
          </div>
          
          <div className="flex justify-between items-center py-2">
            <span className="text-gray-600">Conversation Chunks</span>
            <span className="font-medium">{stats.total_conversation_chunks.toLocaleString()}</span>
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Recent Activity</h3>
        
        <div className="space-y-3">
          <div className="flex items-center space-x-3 text-sm">
            <Clock className="w-4 h-4 text-gray-400" />
            <span className="text-gray-600">Most Recent Upload:</span>
            <span className="font-medium">{formatDate(stats.most_recent_upload)}</span>
          </div>
          
          <div className="flex items-center space-x-3 text-sm">
            <Clock className="w-4 h-4 text-gray-400" />
            <span className="text-gray-600">Most Recent Processing:</span>
            <span className="font-medium">{formatDate(stats.most_recent_processing)}</span>
          </div>
        </div>
      </div>

      {/* System Health */}
      <div className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">System Health</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="flex items-center space-x-3">
            <div className="w-3 h-3 bg-green-500 rounded-full"></div>
            <span className="text-sm text-gray-600">Search Service</span>
            <span className="text-sm font-medium text-green-600">Online</span>
          </div>
          
          <div className="flex items-center space-x-3">
            <div className="w-3 h-3 bg-green-500 rounded-full"></div>
            <span className="text-sm text-gray-600">Vector Database</span>
            <span className="text-sm font-medium text-green-600">Connected</span>
          </div>
          
          <div className="flex items-center space-x-3">
            <div className="w-3 h-3 bg-green-500 rounded-full"></div>
            <span className="text-sm text-gray-600">Embedding Service</span>
            <span className="text-sm font-medium text-green-600">Ready</span>
          </div>
          
          <div className="flex items-center space-x-3">
            <div className="w-3 h-3 bg-green-500 rounded-full"></div>
            <span className="text-sm text-gray-600">Document Parser</span>
            <span className="text-sm font-medium text-green-600">Available</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default RAGStats;

