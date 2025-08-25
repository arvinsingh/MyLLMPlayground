import { useState, useEffect } from 'react';
import { Sidebar } from './components/layout/Sidebar';
import { ChatInterface } from './components/chat/ChatInterface';
import { TextGeneration } from './components/generation/TextGeneration';
import { SettingsPanel } from './components/settings/SettingsPanel';
import { StatisticsPanel } from './components/statistics/StatisticsPanel';
import RAGInterface from './components/rag/RAGInterface';
import { ErrorMessage } from './components/ui/ErrorMessage';
import { api } from './lib/api';

type ViewType = 'chat' | 'generation' | 'settings' | 'statistics' | 'rag';

function App() {
  const [currentView, setCurrentView] = useState<ViewType>('chat');
  const [selectedSessionId, setSelectedSessionId] = useState<string | undefined>('default');
  const [lastChatSessionId, setLastChatSessionId] = useState<string | undefined>('default'); // Track last chat session
  const [conversationRefreshTrigger, setConversationRefreshTrigger] = useState(0);
  const [systemError, setSystemError] = useState<string | null>(null);

  useEffect(() => {
    checkBackendHealth();
  }, []);

  const checkBackendHealth = async () => {
    try {
      await api.getHealth();
      setSystemError(null);
    } catch (err) {
      setSystemError(`Cannot connect to backend: ${err instanceof Error ? err.message : 'Unknown error'}`);
    }
  };

  const handleViewChange = (view: ViewType) => {
    // Store current chat session before switching away from chat
    if (currentView === 'chat' && selectedSessionId) {
      setLastChatSessionId(selectedSessionId);
    }
    
    setCurrentView(view);
    
    if (view === 'generation') {
      // Clear session for generation mode
      setSelectedSessionId(undefined);
    } else if (view === 'chat') {
      // When switching back to chat, restore the last chat session
      if (lastChatSessionId) {
        setSelectedSessionId(lastChatSessionId);
      } else {
        // Fallback to default if no previous session
        setSelectedSessionId('default');
      }
    }
    // For other views (settings, statistics, rag), keep selectedSessionId unchanged
  };

  const handleSelectConversation = (sessionId: string) => {
    setSelectedSessionId(sessionId);
    setLastChatSessionId(sessionId); // Keep track of selected session
    setCurrentView('chat');
  };

  const handleNewConversation = () => {
    setSelectedSessionId('default');
    setLastChatSessionId('default'); // Keep track of new conversation
    setCurrentView('chat');
  };

  const handleSessionCreated = (sessionId: string) => {
    setSelectedSessionId(sessionId);
    setLastChatSessionId(sessionId); // Keep track of created session
    setConversationRefreshTrigger(prev => prev + 1);
  };

  const handleDeleteConversation = (sessionId: string) => {
    if (selectedSessionId === sessionId) {
      setSelectedSessionId(undefined);
    }
    if (lastChatSessionId === sessionId) {
      setLastChatSessionId('default'); // Reset to default if deleted session was the last chat
    }
    setConversationRefreshTrigger(prev => prev + 1);
  };

  const renderMainContent = () => {
    switch (currentView) {
      case 'chat':
        return (
          <ChatInterface
            sessionId={selectedSessionId}
            onSessionCreated={handleSessionCreated}
          />
        );
      case 'generation':
        return <TextGeneration />;
      case 'settings':
        return <SettingsPanel />;
      case 'statistics':
        return <StatisticsPanel />;
      case 'rag':
        return <RAGInterface />;
      default:
        return null;
    }
  };

  return (
    <div className="h-screen bg-gray-50 flex overflow-hidden">
      <Sidebar
        currentView={currentView}
        onViewChange={handleViewChange}
        selectedSessionId={selectedSessionId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
        onDeleteConversation={handleDeleteConversation}
        conversationRefreshTrigger={conversationRefreshTrigger}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* System Error Banner */}
        {systemError && (
          <div className="p-4 bg-red-50 border-b border-red-200">
            <ErrorMessage 
              error={systemError} 
              onDismiss={() => setSystemError(null)}
            />
          </div>
        )}

        {/* Page Content */}
        <main className="flex-1 min-h-0">
          {renderMainContent()}
        </main>
      </div>
    </div>
  );
}

export default App;