import React, { useState, useRef, useCallback } from 'react';
import { FileText, Search, Upload, Plus, X } from 'lucide-react';
import SearchInterface from './SearchInterface';
import DocumentList from './DocumentList';

const RAGInterface: React.FC = () => {
  const [isDragging, setIsDragging] = useState(false);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [uploadCount, setUploadCount] = useState(0);
  const [refreshDocuments, setRefreshDocuments] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const dragCounter = useRef(0);

  const handleUploadComplete = (document: any) => {
    setUploadCount(prev => prev + 1);
    setShowUploadModal(false);
    setRefreshDocuments(prev => prev + 1);
  };

  const handleUploadError = (error: string) => {
    console.error('Upload error:', error);
  };

  const handleResultSelect = (result: any) => {
    console.log('Selected result:', result);
    // Could implement result details modal or navigation
  };

  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounter.current++;
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setIsDragging(true);
    }
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounter.current--;
    if (dragCounter.current === 0) {
      setIsDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    dragCounter.current = 0;

    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      // Auto-upload the first file
      uploadFile(files[0]);
    }
  }, []);

  const uploadFile = async (file: File) => {
    const supportedTypes = ['pdf', 'docx', 'txt'];
    const maxFileSize = 10 * 1024 * 1024; // 10MB
    
    const extension = file.name.split('.').pop()?.toLowerCase();
    
    if (!extension || !supportedTypes.includes(extension)) {
      handleUploadError(`Unsupported file type. Supported types: ${supportedTypes.join(', ')}`);
      return;
    }
    
    if (file.size > maxFileSize) {
      handleUploadError('File size must be less than 10MB');
      return;
    }

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('auto_process', 'true');

      const response = await fetch('/api/rag/documents/upload', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Upload failed');
      }

      const uploadedDoc = await response.json();
      handleUploadComplete(uploadedDoc);
      
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Upload failed';
      handleUploadError(errorMessage);
    }
  };

  const handleAddDocumentClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      uploadFile(files[0]);
    }
  };

  return (
    <div 
      className="h-full flex flex-col"
      onDragEnter={handleDragEnter}
      onDragLeave={handleDragLeave}
      onDragOver={handleDragOver}
      onDrop={handleDrop}
    >
      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        className="hidden"
        accept=".pdf,.docx,.txt"
        onChange={handleFileSelect}
      />

      {/* Global drag overlay */}
      {isDragging && (
        <div className="fixed inset-0 z-50 bg-blue-500 bg-opacity-20 flex items-center justify-center">
          <div className="bg-white rounded-lg shadow-xl p-8 border-2 border-dashed border-blue-400">
            <div className="text-center">
              <Upload className="w-12 h-12 text-blue-500 mx-auto mb-4" />
              <p className="text-lg font-medium text-gray-900">Drop files here to upload</p>
              <p className="text-sm text-gray-600">Supports PDF, Word (.docx), and Text files</p>
            </div>
          </div>
        </div>
      )}

      {/* Header */}
      <div className="flex-shrink-0 bg-white border-b border-gray-200 px-8 py-6">
        <div className="max-w-6xl mx-auto">
          <div className="flex items-center space-x-4">
            <div className="flex items-center justify-center w-12 h-12 bg-blue-100 rounded-xl">
              <FileText className="w-7 h-7 text-blue-600" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Knowledge Base</h1>
              <p className="text-gray-600 mt-1">Search and manage your documents with AI</p>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content - Two Column Layout */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Column - Search */}
        <div className="flex-1 p-6 overflow-hidden">
          <div className="h-full">
            <SearchInterface onResultSelect={handleResultSelect} />
          </div>
        </div>

        {/* Right Column - Documents Sidebar */}
        <div className="w-80 p-6 border-l border-gray-200 bg-white overflow-y-auto">
          <div className="space-y-6">
            {/* Add Document Button */}
            <button
              onClick={handleAddDocumentClick}
              className="w-full flex items-center justify-center space-x-2 p-3 border-2 border-dashed border-gray-300 rounded-lg hover:border-blue-400 hover:bg-blue-50 transition-colors"
            >
              <Plus className="w-5 h-5 text-gray-400" />
              <span className="text-gray-600 font-medium">Add Document</span>
            </button>

            {/* Document List */}
            <div>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Your Documents</h3>
              <DocumentList key={refreshDocuments} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default RAGInterface;
