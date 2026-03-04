import { useEffect } from "react";
import "./PdfViewer.css";

interface PdfViewerProps {
  labId: string;
  pdfId: string;
  title: string;
  onClose: () => void;
}

export default function PdfViewer({ labId, pdfId, title, onClose }: PdfViewerProps) {
  // Close on Escape key
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onClose();
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const pdfUrl = `/api/labs/${labId}/pdfs/${pdfId}/file`;

  return (
    <div className="pdf-viewer-overlay">
      <div className="pdf-viewer-header">
        <span className="pdf-viewer-title">{title}</span>
        <button className="pdf-viewer-close-btn" onClick={onClose}>
          <svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18">
            <path
              fillRule="evenodd"
              d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
              clipRule="evenodd"
            />
          </svg>
        </button>
      </div>
      <iframe className="pdf-viewer-iframe" src={pdfUrl} title={title} />
    </div>
  );
}
