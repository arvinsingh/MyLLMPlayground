import { useState, useEffect } from 'react';
import { Server, Cpu, Activity, RefreshCw, AlertCircle } from 'lucide-react';
import { api } from '../../lib/api';
import { HealthResponse, ModelsResponse } from '../../types/api';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { ErrorMessage } from '../ui/ErrorMessage';

export function SettingsPanel() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadSystemInfo();
  }, []);

  const loadSystemInfo = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const [healthResponse, modelsResponse] = await Promise.all([
        api.getHealth(),
        api.getModels(),
      ]);
      
      setHealth(healthResponse);
      setModels(modelsResponse);
    } catch (err) {
      setError(`Failed to load system information: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    await loadSystemInfo();
    setRefreshing(false);
  };

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Settings & System Info</h1>
          <p className="text-gray-600 mt-1">Monitor system status and configuration</p>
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

      {/* System Health */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Activity className="w-5 h-5 text-green-600" />
          <h2 className="text-lg font-semibold">System Health</h2>
        </div>
        
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <LoadingSpinner size="sm" />
            <span className="ml-3 text-gray-600">Loading system health...</span>
          </div>
        ) : health ? (
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-gray-50 p-4 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <div className={`w-3 h-3 rounded-full ${
                  health.status === 'healthy' ? 'bg-green-500' : 'bg-red-500'
                }`} />
                <span className="font-medium text-gray-700">Status</span>
              </div>
              <p className="text-lg font-semibold capitalize">{health.status}</p>
            </div>
            
            <div className="bg-gray-50 p-4 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <Server className="w-4 h-4 text-gray-600" />
                <span className="font-medium text-gray-700">Backend</span>
              </div>
              <p className="text-lg font-semibold capitalize">{health.backend}</p>
            </div>
            
            <div className="bg-gray-50 p-4 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <Cpu className="w-4 h-4 text-gray-600" />
                <span className="font-medium text-gray-700">Model</span>
              </div>
              <p className="text-sm font-semibold truncate" title={health.model_name}>
                {health.model_name}
              </p>
            </div>
            
            <div className="bg-gray-50 p-4 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <div className={`w-3 h-3 rounded-full ${
                  health.model_loaded ? 'bg-green-500' : 'bg-red-500'
                }`} />
                <span className="font-medium text-gray-700">Model Status</span>
              </div>
              <p className="text-lg font-semibold">
                {health.model_loaded ? 'Loaded' : 'Not Loaded'}
              </p>
            </div>
          </div>
        ) : (
          <div className="text-center py-8 text-gray-500">
            Failed to load system health information
          </div>
        )}
      </div>

      {/* Model Configuration */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Cpu className="w-5 h-5 text-blue-600" />
          <h2 className="text-lg font-semibold">Model Configuration</h2>
        </div>
        
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <LoadingSpinner size="sm" />
            <span className="ml-3 text-gray-600">Loading model configuration...</span>
          </div>
        ) : models ? (
          <div className="space-y-4">
            <div className="bg-primary-50 border border-primary-200 rounded-lg p-4">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-3 h-3 bg-primary-600 rounded-full" />
                <span className="font-medium text-primary-800">Active Model</span>
              </div>
              <p className="text-lg font-semibold text-primary-900">{models.active_model}</p>
            </div>
            
            <div>
              <h3 className="font-medium text-gray-700 mb-3">Available Models</h3>
              <div className="space-y-2">
                {Object.entries(models.models).map(([key, model]) => (
                  <div 
                    key={key}
                    className={`p-3 rounded-lg border ${
                      key === models.active_model 
                        ? 'bg-primary-50 border-primary-200' 
                        : 'bg-gray-50 border-gray-200'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-gray-900">{model.name}</p>
                        <div className="flex items-center gap-4 text-sm text-gray-600 mt-1">
                          <span>Backend: {model.backend}</span>
                          <span>Template: {model.template}</span>
                        </div>
                      </div>
                      {key === models.active_model && (
                        <div className="text-xs bg-primary-100 text-primary-700 px-2 py-1 rounded">
                          Active
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="text-center py-8 text-gray-500">
            Failed to load model configuration
          </div>
        )}
      </div>



      {/* API Information */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Server className="w-5 h-5 text-gray-600" />
          <h2 className="text-lg font-semibold">API Information</h2>
        </div>
        
        <div className="space-y-3">
          <div className="flex items-center gap-2 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <AlertCircle className="w-4 h-4 text-blue-600" />
            <div className="text-sm">
              <div className="font-medium text-blue-800">API Base URL</div>
              <div className="text-blue-600 font-mono">http://localhost:8000</div>
            </div>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
            <div className="p-3 bg-gray-50 rounded-lg">
              <div className="font-medium text-gray-700 mb-1">Documentation</div>
              <a 
                href="http://localhost:8000/docs" 
                target="_blank" 
                rel="noopener noreferrer"
                className="text-primary-600 hover:text-primary-700 font-mono"
              >
                /docs
              </a>
            </div>
            
            <div className="p-3 bg-gray-50 rounded-lg">
              <div className="font-medium text-gray-700 mb-1">Health Check</div>
              <a 
                href="http://localhost:8000/health" 
                target="_blank" 
                rel="noopener noreferrer"
                className="text-primary-600 hover:text-primary-700 font-mono"
              >
                /health
              </a>
            </div>
          </div>
        </div>
      </div>
      </div>
    </div>
  );
}
