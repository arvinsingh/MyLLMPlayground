import React, { useState, useCallback } from 'react';
import { Search, FileText, MessageSquare, Clock, ExternalLink, Loader2 } from 'lucide-react';

interface SearchResult {
  chunk_id: number;
  chunk_type: 'document' | 'conversation';
  content: string;
  similarity_score: number;
  metadata: Record<string, any>;
  source_info: {
    type: string;
    document_id?: number;
    filename?: string;
    file_type?: string;
    session_id?: string;
    conversation_date?: string;
    chunk_index?: number;
  };
  highlighted_content?: string;
}

interface SearchResponse {
  results: SearchResult[];
  query: string;
  total_results: number;
  search_time_ms: number;
  embedding_time_ms?: number;
  retrieval_time_ms?: number;
}

interface SearchInterfaceProps {
  onResultSelect?: (result: SearchResult) => void;
}

const SearchInterface: React.FC<SearchInterfaceProps> = ({ onResultSelect }) => {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchStats, setSearchStats] = useState<{
    totalResults: number;
    searchTime: number;
    embeddingTime?: number;
    retrievalTime?: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    chunkTypes: ['document', 'conversation'] as ('document' | 'conversation')[],
    minSimilarity: 0.3,
    limit: 10
  });

  const performSearch = async (searchQuery: string) => {
    if (!searchQuery.trim()) return;

    setLoading(true);
    setError(null);

    try {
      const searchRequest = {
        query: searchQuery,
        limit: filters.limit,
        chunk_types: filters.chunkTypes,
        min_similarity: filters.minSimilarity
      };

      const response = await fetch('/api/rag/search', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(searchRequest),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Search failed');
      }

      const data: SearchResponse = await response.json();
      setResults(data.results);
      setSearchStats({
        totalResults: data.total_results,
        searchTime: data.search_time_ms,
        embeddingTime: data.embedding_time_ms,
        retrievalTime: data.retrieval_time_ms
      });
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Search failed';
      setError(errorMessage);
      setResults([]);
      setSearchStats(null);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = useCallback((e: React.FormEvent) => {
    e.preventDefault();
    performSearch(query);
  }, [query, filters]);

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      performSearch(query);
    }
  };

  const formatSimilarityScore = (score: number) => {
    return `${(score * 100).toFixed(1)}%`;
  };

  const formatSearchTime = (ms: number) => {
    return ms < 1000 ? `${ms.toFixed(0)}ms` : `${(ms / 1000).toFixed(1)}s`;
  };

  const getSourceIcon = (result: SearchResult) => {
    return result.chunk_type === 'document' ? (
      <FileText className="w-4 h-4 text-blue-500" />
    ) : (
      <MessageSquare className="w-4 h-4 text-green-500" />
    );
  };

  const getSourceLabel = (result: SearchResult) => {
    if (result.chunk_type === 'document') {
      return result.source_info.filename || 'Unknown Document';
    } else {
      const date = result.source_info.conversation_date;
      return date ? `Conversation from ${new Date(date).toLocaleDateString()}` : 'Conversation';
    }
  };

  const renderHighlightedContent = (result: SearchResult) => {
    const content = result.highlighted_content || result.content;
    const maxLength = 300;
    
    if (content.length <= maxLength) {
      return content;
    }
    
    return content.substring(0, maxLength) + '...';
  };

  return (
    <div className="h-full flex flex-col space-y-6">
      {/* Search Input */}
      <form onSubmit={handleSearch} className="space-y-6">
        <div className="relative">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Search through your documents and conversations..."
            className="input-field resize-none w-full"
            style={{
              minHeight: '44px',
              height: Math.min(Math.max(44, query.split('\n').length * 24 + 20), 200) + 'px'
            }}
            disabled={loading}
            rows={1}
          />
          {loading && (
            <Loader2 className="absolute right-3 top-3 w-5 h-5 text-blue-500 animate-spin" />
          )}
        </div>

        {/* Filters */}
        <div className="bg-gray-50 p-6 rounded-lg border border-gray-200">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-3">Search in:</label>
              <div className="space-y-2">
                <label className="flex items-center space-x-2">
                  <input
                    type="checkbox"
                    checked={filters.chunkTypes.includes('document')}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setFilters(f => ({ ...f, chunkTypes: [...f.chunkTypes, 'document'] }));
                      } else {
                        setFilters(f => ({ ...f, chunkTypes: f.chunkTypes.filter(t => t !== 'document') }));
                      }
                    }}
                    className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span className="text-sm text-gray-700">Documents</span>
                </label>
                <label className="flex items-center space-x-2">
                  <input
                    type="checkbox"
                    checked={filters.chunkTypes.includes('conversation')}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setFilters(f => ({ ...f, chunkTypes: [...f.chunkTypes, 'conversation'] }));
                      } else {
                        setFilters(f => ({ ...f, chunkTypes: f.chunkTypes.filter(t => t !== 'conversation') }));
                      }
                    }}
                    className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span className="text-sm text-gray-700">Conversations</span>
                </label>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-3">Minimum Similarity:</label>
              <select
                value={filters.minSimilarity}
                onChange={(e) => setFilters(f => ({ ...f, minSimilarity: parseFloat(e.target.value) }))}
                className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value={0.1}>10%</option>
                <option value={0.3}>30%</option>
                <option value={0.5}>50%</option>
                <option value={0.7}>70%</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-3">Results Limit:</label>
              <select
                value={filters.limit}
                onChange={(e) => setFilters(f => ({ ...f, limit: parseInt(e.target.value) }))}
                className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value={5}>5</option>
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
              </select>
            </div>
          </div>
        </div>
      </form>

      {/* Search Stats */}
      {searchStats && (
        <div className="bg-blue-50 border border-blue-200 p-4 rounded-lg">
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-700">
              <Clock className="inline w-4 h-4 text-blue-500 mr-2" />
              <span>Total: {formatSearchTime(searchStats.searchTime)}</span>
              {searchStats.embeddingTime && (
                <span className="ml-8">Embedding: {formatSearchTime(searchStats.embeddingTime)}</span>
              )}
              {searchStats.retrievalTime && (
                <span className="ml-8">Retrieval: {formatSearchTime(searchStats.retrievalTime)}</span>
              )}
            </div>
            <div className="text-sm font-medium text-blue-700">
              {searchStats.totalResults} result{searchStats.totalResults !== 1 ? 's' : ''}
            </div>
          </div>
        </div>
      )}

      {/* Error Display */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
          <p className="text-red-700">{error}</p>
        </div>
      )}

      {/* Results */}
      <div className="flex-1 overflow-y-auto space-y-4">
        {results.map((result, index) => (
          <div
            key={`${result.chunk_type}-${result.chunk_id}-${index}`}
            className="bg-white border border-gray-200 rounded-lg shadow-sm hover:shadow-md transition-all duration-200 cursor-pointer"
            onClick={() => onResultSelect?.(result)}
          >
            {/* Result Header */}
            <div className="flex items-center justify-between p-4 border-b border-gray-100">
              <div className="flex items-center space-x-3 min-w-0 flex-1">
                <div className="flex-shrink-0">
                  {getSourceIcon(result)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-gray-900 truncate">
                    {getSourceLabel(result)}
                  </div>
                  {result.source_info.file_type && (
                    <div className="mt-1">
                      <span className="inline-flex items-center px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">
                        {result.source_info.file_type.toUpperCase()}
                      </span>
                    </div>
                  )}
                </div>
              </div>
              <div className="flex items-center space-x-3 flex-shrink-0">
                <div className="text-right">
                  <div className="text-sm font-medium text-blue-600">
                    {formatSimilarityScore(result.similarity_score)}
                  </div>
                  <div className="text-xs text-gray-500">similarity</div>
                </div>
                <ExternalLink className="w-4 h-4 text-gray-400" />
              </div>
            </div>

            {/* Result Content */}
            <div className="p-4">
              <div className="space-y-3">
                <div 
                  className="text-gray-700 leading-relaxed text-sm"
                  dangerouslySetInnerHTML={{
                    __html: renderHighlightedContent(result)
                      .replace(/\*\*(.*?)\*\*/g, '<mark class="bg-yellow-200 px-1 rounded">$1</mark>')
                  }}
                />
                
                {/* Metadata */}
                <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-gray-100">
                  {result.chunk_type === 'document' && result.source_info.chunk_index !== undefined && (
                    <span className="inline-flex items-center text-xs text-gray-500">
                      <span className="w-2 h-2 bg-blue-400 rounded-full mr-2"></span>
                      Chunk {result.source_info.chunk_index + 1}
                    </span>
                  )}
                  {result.metadata.token_count && (
                    <span className="inline-flex items-center text-xs text-gray-500">
                      <span className="w-2 h-2 bg-green-400 rounded-full mr-2"></span>
                      {result.metadata.token_count} tokens
                    </span>
                  )}
                  {result.chunk_type === 'conversation' && result.metadata.message_count && (
                    <span className="inline-flex items-center text-xs text-gray-500">
                      <span className="w-2 h-2 bg-purple-400 rounded-full mr-2"></span>
                      {result.metadata.message_count} messages
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Empty State */}
      {!loading && results.length === 0 && query && (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center py-12">
            <Search className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-600 mb-2">No results found</h3>
            <p className="text-gray-500">
              Try adjusting your search terms or reducing the minimum similarity threshold.
            </p>
          </div>
        </div>
      )}

      {/* Initial State */}
      {!loading && results.length === 0 && !query && (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center py-16">
            <Search className="w-16 h-16 text-blue-400 mx-auto mb-6" />
            <h3 className="text-xl font-semibold text-gray-800 mb-3">Search Your Knowledge Base</h3>
            <p className="text-gray-600 max-w-md mx-auto">
              Enter a natural language query to search through your uploaded documents and conversation history.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default SearchInterface;
