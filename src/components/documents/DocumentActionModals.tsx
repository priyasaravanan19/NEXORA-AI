"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, Pencil, X } from "lucide-react";
import { DocumentRecord } from "@/data/documentsData";

interface RenameDocumentModalProps {
  document: DocumentRecord;
  onCancel: () => void;
  onConfirmRename: (newName: string) => void;
}

export function RenameDocumentModal({
  document,
  onCancel,
  onConfirmRename,
}: RenameDocumentModalProps) {
  const [nameInput, setNameInput] = useState(document.name);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onCancel]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = nameInput.trim();
    if (!trimmed) {
      setError("Please enter a valid document name.");
      return;
    }
    onConfirmRename(trimmed);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="rename-doc-title"
      onClick={onCancel}
    >
      <div
        className="relative w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onCancel}
          className="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
          aria-label="Close rename modal"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#3B82F6]/50 bg-[#142B49] text-[#60A5FA]">
            <Pencil className="w-4 h-4" />
          </div>
          <div>
            <h2 id="rename-doc-title" className="text-lg font-bold text-[#F8FAFC]">
              Rename Document
            </h2>
            <p className="font-mono text-[11px] text-[#60A5FA]">
              {document.id}
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {error && (
            <p className="rounded-lg border border-[#60A5FA]/50 bg-[#142B49] px-3 py-2 text-xs text-[#DBEAFE]">
              {error}
            </p>
          )}

          <div>
            <label
              htmlFor="rename-doc-input"
              className="block text-xs font-semibold text-[#F8FAFC] mb-1.5"
            >
              Document Name
            </label>
            <input
              id="rename-doc-input"
              type="text"
              value={nameInput}
              onChange={(e) => {
                setNameInput(e.target.value);
                setError(null);
              }}
              autoFocus
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-sm text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-1">
            <button
              type="button"
              onClick={onCancel}
              className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2 text-xs sm:text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-4 py-2 text-xs sm:text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
            >
              Save Name
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface DeleteDocumentModalProps {
  document: DocumentRecord | null;
  onCancel: () => void;
  onConfirmDelete: () => void;
}

export function DeleteDocumentModal({
  document,
  onCancel,
  onConfirmDelete,
}: DeleteDocumentModalProps) {
  useEffect(() => {
    if (!document) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [document, onCancel]);

  if (!document) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-doc-title"
      onClick={onCancel}
    >
      <div
        className="relative w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onCancel}
          className="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
          aria-label="Close delete confirmation"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#60A5FA]/50 bg-[#142B49] text-[#93C5FD]">
            <AlertCircle className="w-5 h-5" />
          </div>
          <div>
            <h2 id="delete-doc-title" className="text-lg font-bold text-[#F8FAFC]">
              Delete Document
            </h2>
            <p className="font-mono text-[11px] text-[#60A5FA]">
              {document.id}
            </p>
          </div>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-[#A9BBD1]">
          Are you sure you want to remove{" "}
          <span className="font-semibold text-[#F8FAFC] break-all">
            {document.name}
          </span>{" "}
          from the document list? This updates local frontend state only.
        </p>

        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2 text-xs sm:text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirmDelete}
            className="rounded-xl border border-[#60A5FA]/70 bg-[#1D4ED8]/45 hover:bg-[#2563EB]/65 px-4 py-2 text-xs sm:text-sm font-semibold text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Confirm Delete
          </button>
        </div>
      </div>
    </div>
  );
}
