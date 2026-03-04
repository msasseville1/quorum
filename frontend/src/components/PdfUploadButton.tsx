import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";

interface PdfUploadButtonProps {
  labId: string;
}

export default function PdfUploadButton({ labId }: PdfUploadButtonProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      const res = await api.post(`/labs/${labId}/pdfs`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            setUploadProgress(pct);
          }
        },
      });
      return res.data;
    },
    onSuccess: () => {
      setUploadProgress(null);
      setToast("PDF uploaded successfully");
      setTimeout(() => setToast(null), 3000);
      void queryClient.invalidateQueries({ queryKey: ["lab-recommendations", labId] });
      void queryClient.invalidateQueries({ queryKey: ["timeline"] });
    },
    onError: () => {
      setUploadProgress(null);
      setToast("Failed to upload PDF");
      setTimeout(() => setToast(null), 3000);
    },
  });

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      uploadMutation.mutate(file);
    }
    // Reset the input so the same file can be re-selected
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  return (
    <>
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf"
        style={{ display: "none" }}
        onChange={handleFileChange}
      />
      <button
        className="lab-rec-btn"
        onClick={() => fileInputRef.current?.click()}
        disabled={uploadMutation.isPending}
        style={{ background: "#16a34a" }}
      >
        <svg viewBox="0 0 20 20" fill="currentColor">
          <path
            fillRule="evenodd"
            d="M3 17a1 1 0 011-1h12a1 1 0 110 2H4a1 1 0 01-1-1zM6.293 6.707a1 1 0 010-1.414l3-3a1 1 0 011.414 0l3 3a1 1 0 01-1.414 1.414L11 5.414V13a1 1 0 11-2 0V5.414L7.707 6.707a1 1 0 01-1.414 0z"
            clipRule="evenodd"
          />
        </svg>
        {uploadMutation.isPending
          ? uploadProgress !== null
            ? `Uploading ${uploadProgress}%`
            : "Uploading..."
          : "Upload PDF"}
      </button>

      {/* Toast notification */}
      {toast && (
        <div
          style={{
            position: "fixed",
            bottom: 24,
            right: 24,
            background: toast.includes("Failed") ? "#dc2626" : "#16a34a",
            color: "#ffffff",
            padding: "10px 20px",
            borderRadius: 8,
            fontSize: 13,
            fontWeight: 500,
            boxShadow: "0 4px 12px rgba(0,0,0,0.15)",
            zIndex: 2000,
            animation: "modal-fade-in 0.15s ease",
          }}
        >
          {toast}
        </div>
      )}
    </>
  );
}
