import { User, Bot, Settings } from 'lucide-react';
import { Message } from '../../types/api';
import { cn } from '../../lib/utils';

interface MessageBubbleProps {
  message: Message;
  timestamp?: string;
}

export function MessageBubble({ message, timestamp }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isSystem = message.role === 'system';

  if (isSystem) {
    return (
      <div className="message-system flex items-center gap-2">
        <Settings className="w-4 h-4" />
        <span className="font-medium">System:</span>
        <span>{message.content}</span>
      </div>
    );
  }

  return (
    <div className={cn('flex gap-3', isUser ? 'flex-row-reverse' : 'flex-row')}>
      <div className={cn(
        'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
        isUser ? 'bg-primary-600 text-white' : 'bg-gray-600 text-white'
      )}>
        {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
      </div>
      
      <div className={cn(
        'max-w-[70%] rounded-lg p-4',
        isUser ? 'message-user' : 'message-assistant'
      )}>
        <div className="whitespace-pre-wrap break-words">
          {message.content}
        </div>
        {timestamp && (
          <div className={cn(
            'text-xs mt-2 opacity-60',
            isUser ? 'text-primary-700' : 'text-gray-600'
          )}>
            {new Date(timestamp).toLocaleTimeString()}
          </div>
        )}
      </div>
    </div>
  );
}
