import { useState } from 'react';
import { MessageCircle, Wand2, Settings, BarChart3, Plus, X, Menu, Search } from 'lucide-react';
import { ConversationList } from '../conversations/ConversationList';
import { cn } from '../../lib/utils';

interface SidebarProps {
  currentView: 'chat' | 'generation' | 'settings' | 'statistics' | 'rag';
  onViewChange: (view: 'chat' | 'generation' | 'settings' | 'statistics' | 'rag') => void;
  selectedSessionId?: string;
  onSelectConversation: (sessionId: string) => void;
  onNewConversation: () => void;
  onDeleteConversation?: (sessionId: string) => void;
  conversationRefreshTrigger?: number;
}

export function Sidebar({
  currentView,
  onViewChange,
  selectedSessionId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  conversationRefreshTrigger,
}: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  const navigationItems = [
    { id: 'chat' as const, label: 'Chat', icon: MessageCircle },
    { id: 'generation' as const, label: 'Generation', icon: Wand2 },
    { id: 'rag' as const, label: 'Knowledge', icon: Search },
    { id: 'statistics' as const, label: 'Statistics', icon: BarChart3 },
    { id: 'settings' as const, label: 'Settings', icon: Settings },
  ];

  const sidebarContent = (
    <div className="h-full flex flex-col bg-white border-r border-gray-200 overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <h1 className={cn(
            "font-bold text-gray-900 transition-all",
            isCollapsed ? "text-lg" : "text-xl"
          )}>
            {isCollapsed ? "LLM" : "LLM Playground"}
          </h1>
          <button
            onClick={() => setIsCollapsed(!isCollapsed)}
            className="hidden lg:block p-1 rounded-md hover:bg-gray-100 transition-colors"
          >
            {isCollapsed ? <Menu className="w-4 h-4" /> : <X className="w-4 h-4" />}
          </button>
          <button
            onClick={() => setIsMobileOpen(false)}
            className="lg:hidden p-1 rounded-md hover:bg-gray-100 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Navigation */}
      <div className="p-4 border-b border-gray-200">
        <nav className="space-y-1">
          {navigationItems.map((item) => {
            const Icon = item.icon;
            const isActive = currentView === item.id;
            
            return (
              <button
                key={item.id}
                onClick={() => {
                  onViewChange(item.id);
                  setIsMobileOpen(false);
                }}
                className={cn(
                  "w-full flex items-center gap-3 px-3 py-2 rounded-lg text-left transition-colors",
                  isActive 
                    ? "bg-primary-100 text-primary-700 font-medium" 
                    : "text-gray-700 hover:bg-gray-100"
                )}
              >
                <Icon className="w-5 h-5 flex-shrink-0" />
                {!isCollapsed && <span>{item.label}</span>}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Conversations Section */}
      {currentView === 'chat' && !isCollapsed && (
        <div className="flex-1 flex flex-col min-h-0">
          {/* New Conversation Button - Always Visible */}
          <div className="p-4 border-b border-gray-200 flex-shrink-0">
            <button
              onClick={() => {
                onNewConversation();
                setIsMobileOpen(false);
              }}
              className="w-full btn-primary flex items-center justify-center gap-2"
            >
              <Plus className="w-4 h-4" />
              New Conversation
            </button>
          </div>
          
          {/* Scrollable Conversations List */}
          <div className="flex-1 overflow-y-auto p-4 min-h-0">
            <ConversationList
              selectedSessionId={selectedSessionId}
              onSelectConversation={(sessionId) => {
                onSelectConversation(sessionId);
                setIsMobileOpen(false);
              }}
              onDeleteConversation={onDeleteConversation}
              refreshTrigger={conversationRefreshTrigger}
            />
          </div>
        </div>
      )}

      {/* Collapsed state - show icons only */}
      {isCollapsed && currentView === 'chat' && (
        <div className="p-4">
          <button
            onClick={() => onNewConversation()}
            className="w-full p-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors"
            title="New Conversation"
          >
            <Plus className="w-5 h-5 mx-auto" />
          </button>
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <div className={cn(
        "hidden lg:block transition-all duration-300 ease-in-out",
        isCollapsed ? "w-20" : "w-96"
      )}>
        {sidebarContent}
      </div>

      {/* Mobile Menu Button */}
      <button
        onClick={() => setIsMobileOpen(true)}
        className="lg:hidden fixed top-4 left-4 z-50 p-2 bg-white rounded-lg shadow-md border border-gray-200"
      >
        <Menu className="w-5 h-5" />
      </button>

      {/* Mobile Sidebar Overlay */}
      {isMobileOpen && (
        <div className="lg:hidden fixed inset-0 z-40">
          <div className="absolute inset-0 bg-black/50" onClick={() => setIsMobileOpen(false)} />
          <div className="absolute left-0 top-0 bottom-0 w-80 max-w-[85vw]">
            {sidebarContent}
          </div>
        </div>
      )}
    </>
  );
}
