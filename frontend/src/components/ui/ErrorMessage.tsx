import { AlertCircle, X } from 'lucide-react';
import { cn } from '../../lib/utils';

interface ErrorMessageProps {
  error: string | Error;
  onDismiss?: () => void;
  className?: string;
}

export function ErrorMessage({ error, onDismiss, className }: ErrorMessageProps) {
  const errorText = typeof error === 'string' ? error : error.message;

  return (
    <div className={cn('bg-red-50 border border-red-200 rounded-lg p-4', className)}>
      <div className="flex items-start">
        <AlertCircle className="w-5 h-5 text-red-600 mt-0.5 flex-shrink-0" />
        <div className="ml-3 flex-1">
          <p className="text-sm text-red-800">{errorText}</p>
        </div>
        {onDismiss && (
          <button
            onClick={onDismiss}
            className="ml-3 flex-shrink-0 p-1 rounded-md hover:bg-red-100 transition-colors"
          >
            <X className="w-4 h-4 text-red-600" />
          </button>
        )}
      </div>
    </div>
  );
}
