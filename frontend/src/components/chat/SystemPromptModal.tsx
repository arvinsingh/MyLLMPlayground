import { useState } from 'react';
import { X, User } from 'lucide-react';
import { DEFAULT_SYSTEM_PROMPTS, DEFAULT_SYSTEM_PROMPT, SystemPromptKey } from '../../config/defaults';

interface SystemPromptModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (systemPrompt: string) => void;
  defaultPrompt?: string;
}

export function SystemPromptModal({ isOpen, onClose, onConfirm, defaultPrompt }: SystemPromptModalProps) {
  const [selectedPreset, setSelectedPreset] = useState<SystemPromptKey>('helpful');
  const [customPrompt, setCustomPrompt] = useState(defaultPrompt || DEFAULT_SYSTEM_PROMPT);
  const [useCustom, setUseCustom] = useState(false);

  if (!isOpen) return null;

  const handleConfirm = () => {
    const prompt = useCustom ? customPrompt : DEFAULT_SYSTEM_PROMPTS[selectedPreset];
    onConfirm(prompt);
    onClose();
  };

  const handlePresetChange = (preset: SystemPromptKey) => {
    setSelectedPreset(preset);
    setCustomPrompt(DEFAULT_SYSTEM_PROMPTS[preset]);
  };

  return (
    <div className="absolute inset-4 z-10 flex items-center justify-center">
      <div className="absolute inset-0 bg-black opacity-30 rounded-lg" onClick={onClose} />
      <div className="relative bg-white rounded-xl shadow-2xl border border-gray-300 w-full max-w-xl mx-4 max-h-[70vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 flex-shrink-0">
          <div className="flex items-center gap-2">
            <User className="w-5 h-5 text-primary-600" />
            <h2 className="text-lg font-semibold text-gray-900">System Prompt</h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-6 flex-1 overflow-y-auto">
          {/* Preset Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-4">
              Choose a preset or create custom:
            </label>
            <div className="space-y-3">
              {Object.entries(DEFAULT_SYSTEM_PROMPTS).map(([key, prompt]) => (
                <label key={key} className="flex items-start gap-3 p-3 rounded-lg border border-gray-200 hover:bg-blue-50 hover:border-blue-200 cursor-pointer transition-colors">
                  <input
                    type="radio"
                    name="promptType"
                    checked={!useCustom && selectedPreset === key}
                    onChange={() => {
                      setUseCustom(false);
                      handlePresetChange(key as SystemPromptKey);
                    }}
                    className="mt-1 text-primary-600"
                  />
                  <div className="flex-1">
                    <div className="font-medium text-gray-900 capitalize">{key}</div>
                    <div className="text-sm text-gray-600 mt-1">{prompt}</div>
                  </div>
                </label>
              ))}
              
              <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-200 hover:bg-blue-50 hover:border-blue-200 cursor-pointer transition-colors">
                <input
                  type="radio"
                  name="promptType"
                  checked={useCustom}
                  onChange={() => setUseCustom(true)}
                  className="mt-1 text-primary-600"
                />
                <div className="flex-1">
                  <div className="font-medium text-gray-900">Custom</div>
                  <div className="text-sm text-gray-600 mt-1">Write your own system prompt</div>
                </div>
              </label>
            </div>
          </div>

          {/* Custom Prompt Input */}
          {useCustom && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Custom System Prompt:
              </label>
              <textarea
                value={customPrompt}
                onChange={(e) => setCustomPrompt(e.target.value)}
                placeholder="Enter your custom system prompt..."
                className="input-field min-h-[100px] resize-y"
                rows={4}
              />
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 p-6 border-t border-gray-200 bg-gray-50 flex-shrink-0">
          <button
            onClick={onClose}
            className="btn-secondary"
          >
            Cancel
          </button>
          <button
            onClick={handleConfirm}
            className="btn-primary"
            disabled={useCustom && !customPrompt.trim()}
          >
            Start Conversation
          </button>
        </div>
      </div>
    </div>
  );
}
