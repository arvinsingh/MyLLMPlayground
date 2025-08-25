import { useState } from 'react';
import { Copy, Download, Wand2 } from 'lucide-react';
import { api } from '../../lib/api';
import { GenerationParameters, GenerationResponse } from '../../types/api';
import { LoadingSpinner } from '../ui/LoadingSpinner';
import { ErrorMessage } from '../ui/ErrorMessage';
import { MessageInput } from '../chat/MessageInput';

const DEFAULT_PARAMETERS: GenerationParameters = {
  temperature: 0.7,
  top_p: 0.9,
  top_k: 50,
  max_tokens: 512,
  repetition_penalty: 1.1,
};

export function TextGeneration() {
  const [prompt, setPrompt] = useState('');
  const [response, setResponse] = useState<GenerationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [parameters] = useState<GenerationParameters>(DEFAULT_PARAMETERS);

  const handleGenerate = async (promptText: string, params?: GenerationParameters) => {
    if (!promptText.trim()) return;

    setLoading(true);
    setError(null);
    setPrompt(promptText);

    try {
      const result = await api.generateText({
        prompt: promptText,
        parameters: params || parameters,
      });
      setResponse(result);
    } catch (err) {
      setError(`Generation failed: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => {
    if (response?.generated_text) {
      navigator.clipboard.writeText(response.generated_text);
    }
  };

  const handleDownload = () => {
    if (response) {
      const content = `Prompt: ${response.prompt}\n\n---\n\nGenerated Text:\n${response.generated_text}\n\n---\n\nParameters:\n${JSON.stringify(response.parameters_used, null, 2)}\n\nModel: ${response.model_name}\nBackend: ${response.backend}`;
      
      const blob = new Blob([content], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `generation-${Date.now()}.txt`;
      a.click();
      URL.revokeObjectURL(url);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      <div className="text-center">
        <div className="flex items-center justify-center gap-2 mb-2">
          <Wand2 className="w-6 h-6 text-primary-600" />
          <h1 className="text-2xl font-bold text-gray-900">Text Generation</h1>
        </div>
        <p className="text-gray-600">Continue and expand your writing with AI assistance</p>
      </div>

      {/* Unified Input Section */}
      <div className="card">
        <h2 className="text-lg font-semibold mb-4">Generate Text</h2>
        <MessageInput
          onSendMessage={handleGenerate}
          loading={loading}
          disabled={loading}
          placeholder="Begin typing and let AI complete your thoughts... (e.g., 'The most important lesson I learned was')"
          showSettings={true}
        />
        <div className="mt-2 text-sm text-gray-500">
          Use the settings button to adjust generation parameters like temperature, max tokens, etc.
        </div>
      </div>

      {/* Loading Display */}
      {loading && (
        <div className="card">
          <div className="flex items-center justify-center gap-3 py-8">
            <LoadingSpinner size="lg" />
            <div className="text-center">
              <div className="text-lg font-medium text-gray-700">Generating your text...</div>
              <div className="text-sm text-gray-500 mt-1">This may take up to 2 minutes for complex prompts</div>
            </div>
          </div>
        </div>
      )}

      {/* Error Display */}
      {error && (
        <ErrorMessage error={error} onDismiss={() => setError(null)} />
      )}

      {/* Results Section */}
      {response && (
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold">Generated Text</h2>
            <div className="flex gap-2">
              <button
                onClick={handleCopy}
                className="btn-secondary flex items-center gap-2"
              >
                <Copy className="w-4 h-4" />
                Copy
              </button>
              <button
                onClick={handleDownload}
                className="btn-secondary flex items-center gap-2"
              >
                <Download className="w-4 h-4" />
                Download
              </button>
            </div>
          </div>

          {/* Original Prompt */}
          <div className="mb-4 p-3 bg-gray-50 rounded-lg border">
            <h3 className="text-sm font-medium text-gray-700 mb-2">Original Prompt:</h3>
            <p className="text-sm text-gray-600 whitespace-pre-wrap">{response.prompt}</p>
          </div>

          {/* Generated Text */}
          <div className="mb-4 p-4 bg-white border border-gray-200 rounded-lg">
            <div className="whitespace-pre-wrap text-gray-900 leading-relaxed">
              {response.generated_text}
            </div>
          </div>

          {/* Metadata */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div className="bg-gray-50 p-3 rounded-lg">
              <div className="font-medium text-gray-700">Model</div>
              <div className="text-gray-600">{response.model_name}</div>
            </div>
            <div className="bg-gray-50 p-3 rounded-lg">
              <div className="font-medium text-gray-700">Backend</div>
              <div className="text-gray-600">{response.backend}</div>
            </div>
            <div className="bg-gray-50 p-3 rounded-lg">
              <div className="font-medium text-gray-700">Length</div>
              <div className="text-gray-600">{response.generated_text.length} chars</div>
            </div>
          </div>

          {/* Parameters Used */}
          <details className="mt-4">
            <summary className="cursor-pointer text-sm font-medium text-gray-700 hover:text-gray-900">
              View Generation Parameters
            </summary>
            <div className="mt-2 p-3 bg-gray-50 rounded-lg">
              <pre className="text-xs text-gray-600 overflow-x-auto">
                {JSON.stringify(response.parameters_used, null, 2)}
              </pre>
            </div>
          </details>
        </div>
      )}
    </div>
  );
}
