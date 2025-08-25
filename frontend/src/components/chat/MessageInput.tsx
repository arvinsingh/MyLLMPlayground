import { useState, KeyboardEvent } from 'react';
import { Send, Settings } from 'lucide-react';
import { GenerationParameters } from '../../types/api';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { cn } from '../../lib/utils';

interface MessageInputProps {
  onSendMessage: (message: string, parameters?: GenerationParameters) => void;
  disabled?: boolean;
  loading?: boolean;
  placeholder?: string;
  showSettings?: boolean;
}

const DEFAULT_PARAMETERS: GenerationParameters = {
  temperature: 0.7,
  top_p: 0.9,
  top_k: 50,
  max_tokens: 512,
  repetition_penalty: 1.1,
};

export function MessageInput({ 
  onSendMessage, 
  disabled = false, 
  loading = false,
  placeholder = "Type your message...",
  showSettings = true
}: MessageInputProps) {
  const [message, setMessage] = useState('');
  const [parameters, setParameters] = useState<GenerationParameters>(DEFAULT_PARAMETERS);
  const [showParameterPanel, setShowParameterPanel] = useState(false);

  const handleSubmit = () => {
    if (!message.trim() || disabled || loading) return;
    
    onSendMessage(message.trim(), parameters);
    setMessage('');
  };

  const handleKeyPress = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="border-t border-gray-200 bg-white p-4">
      {showParameterPanel && showSettings && (
        <div className="mb-4 p-4 bg-gray-50 rounded-lg border">
          <h3 className="text-sm font-medium text-gray-700 mb-3">Generation Parameters</h3>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs text-gray-600 mb-1">Temperature</label>
              <input
                type="number"
                min="0"
                max="2"
                step="0.1"
                value={parameters.temperature}
                onChange={(e) => setParameters(prev => ({ ...prev, temperature: parseFloat(e.target.value) }))}
                className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Top P</label>
              <input
                type="number"
                min="0"
                max="1"
                step="0.1"
                value={parameters.top_p}
                onChange={(e) => setParameters(prev => ({ ...prev, top_p: parseFloat(e.target.value) }))}
                className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Top K</label>
              <input
                type="number"
                min="1"
                max="100"
                value={parameters.top_k}
                onChange={(e) => setParameters(prev => ({ ...prev, top_k: parseInt(e.target.value) }))}
                className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Max Tokens</label>
              <input
                type="number"
                min="1"
                max="4096"
                value={parameters.max_tokens}
                onChange={(e) => setParameters(prev => ({ ...prev, max_tokens: parseInt(e.target.value) }))}
                className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Repetition Penalty</label>
              <input
                type="number"
                min="0"
                max="2"
                step="0.1"
                value={parameters.repetition_penalty}
                onChange={(e) => setParameters(prev => ({ ...prev, repetition_penalty: parseFloat(e.target.value) }))}
                className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
          </div>
        </div>
      )}
      
      <div className="flex gap-2">
        {showSettings && (
          <button
            onClick={() => setShowParameterPanel(!showParameterPanel)}
            className={cn(
              'p-2 rounded-lg transition-colors',
              showParameterPanel 
                ? 'bg-primary-100 text-primary-700' 
                : 'bg-gray-100 hover:bg-gray-200 text-gray-600'
            )}
            disabled={disabled}
          >
            <Settings className="w-5 h-5" />
          </button>
        )}
        
        <div className="flex gap-2 items-start w-full">
          <div className="flex-1">
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder={placeholder}
              disabled={disabled || loading}
              className="input-field resize-none w-full"
              rows={1}
              style={{
                minHeight: '44px',
                height: Math.min(Math.max(44, message.split('\n').length * 24 + 20), 200) + 'px'
              }}
            />
          </div>
          
          <button
            onClick={handleSubmit}
            disabled={!message.trim() || disabled || loading}
            className="p-2 h-11 rounded-lg bg-primary-600 hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed text-white transition-colors flex items-center justify-center"
          >
            {loading ? (
              <LoadingSpinner size="sm" className="border-white border-t-white/30" />
            ) : (
              <Send className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
