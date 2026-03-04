import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../api/client";
import "./RecommendPaperModal.css";

interface RecommendPaperModalProps {
  labId: string;
  onClose: () => void;
}

export default function RecommendPaperModal({ labId, onClose }: RecommendPaperModalProps) {
  const [doi, setDoi] = useState("");
  const [note, setNote] = useState("");
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: () =>
      api.post(`/labs/${labId}/recommendations`, { doi: doi.trim(), note: note.trim() || undefined }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lab-recommendations", labId] });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!doi.trim()) return;
    mutation.mutate();
  }

  function handleOverlayClick(e: React.MouseEvent) {
    if (e.target === e.currentTarget) {
      onClose();
    }
  }

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-content">
        <div className="modal-header">
          <h2 className="modal-title">Recommend a Paper</h2>
          <button className="modal-close-btn" onClick={onClose}>
            <svg viewBox="0 0 20 20" fill="currentColor" width="16" height="16">
              <path
                fillRule="evenodd"
                d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                clipRule="evenodd"
              />
            </svg>
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <input
            className="modal-input"
            type="text"
            placeholder="DOI (e.g. 10.1234/example.2024)"
            value={doi}
            onChange={(e) => setDoi(e.target.value)}
            autoFocus
            required
          />

          <textarea
            className="recommend-modal-textarea"
            placeholder="Add a note (optional)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={3}
          />

          {mutation.isError && (
            <div className="modal-error">
              {(mutation.error as Error)?.message ??
                "Failed to recommend paper. Please check the DOI and try again."}
            </div>
          )}

          <div className="modal-actions">
            <button type="button" className="modal-cancel-btn" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="modal-submit-btn"
              disabled={mutation.isPending || !doi.trim()}
            >
              {mutation.isPending ? "Recommending..." : "Recommend"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
