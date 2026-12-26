"use client";

import React, { useRef, useState } from "react";
import { Loader2, UploadCloud } from "lucide-react";

export const MAX_DOC_BYTES = 10 * 1024 * 1024;
export const ALLOWED_DOC_EXTENSIONS = [
  "pdf",
  "docx",
  "txt",
  "jpg",
  "jpeg",
  "png",
];

interface DocumentUploadSectionProps {
  defaultOwnerId: string;
  defaultOwnerType: "STUDENT" | "FACULTY" | "INSTITUTION";
  canUploadOtherOwners: boolean;
  uploading: boolean;
  onUpload: (payload: {
    file: File;
    owner_id: string;
    owner_type: "STUDENT" | "FACULTY" | "INSTITUTION";
    document_type: string;
    auto_process: boolean;
    allow_duplicate: boolean;
  }) => Promise<void>;
}

const DOC_TYPE_OPTIONS = [
  "Marksheet",
  "Student ID / Identity Proof",
  "Admission Application",
  "Scholarship Application",
  "Attendance Report",
  "Faculty Profile",
  "Research Proposal",
  "Research Report",
  "Bonafide Certificate",
  "Transfer Certificate",
  "Fee Receipt",
  "Other College Document",
];

export function DocumentUploadSection({
  defaultOwnerId,
  defaultOwnerType,
  canUploadOtherOwners,
  uploading,
  onUpload,
}: DocumentUploadSectionProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [ownerId, setOwnerId] = useState(defaultOwnerId);
  const [ownerType, setOwnerType] = useState<
    "STUDENT" | "FACULTY" | "INSTITUTION"
  >(defaultOwnerType);
  const [docType, setDocType] = useState("Marksheet");
  const [autoProcess, setAutoProcess] = useState(true);
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const validateAndStageFile = (file: File | null) => {
    setValidationError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    if (!ALLOWED_DOC_EXTENSIONS.includes(ext)) {
      setValidationError(
        `Unsupported extension ".${ext}". Allowed formats: PDF, DOCX, TXT, JPG, JPEG, PNG.`
      );
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_DOC_BYTES) {
      setValidationError(
        `File "${file.name}" is ${(file.size / (1024 * 1024)).toFixed(
          2
        )} MB, exceeding the backend 10 MB upload limit.`
      );
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!selectedFile) {
      setValidationError("Select a PDF, DOCX, TXT, JPG, JPEG, or PNG file.");
      return;
    }
    const effectiveOwnerId = ownerId.trim() || defaultOwnerId;
    if (!effectiveOwnerId) {
      setValidationError("Owner ID is required.");
      return;
    }
    await onUpload({
      file: selectedFile,
      owner_id: effectiveOwnerId,
      owner_type: ownerType,
      document_type: docType,
      auto_process: autoProcess,
      allow_duplicate: allowDuplicate,
    });
    setSelectedFile(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <section
      aria-label="Document Upload"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 sm:p-6 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Upload Document to Backend Intelligence Pipeline
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Max 10 MB · SHA-256 duplicate protection · Tesseract OCR & Gemini
            classification
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label
              htmlFor="doc-owner-id"
              className="block font-mono text-[10px] uppercase text-[#60A5FA] mb-1"
            >
              Owner ID
            </label>
            <input
              id="doc-owner-id"
              type="text"
              value={ownerId}
              disabled={!canUploadOtherOwners}
              onChange={(e) => setOwnerId(e.target.value)}
              placeholder="e.g. STU1025 or student-01"
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] disabled:opacity-65 px-3 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="doc-owner-type"
              className="block font-mono text-[10px] uppercase text-[#60A5FA] mb-1"
            >
              Owner Type
            </label>
            <select
              id="doc-owner-type"
              value={ownerType}
              disabled={!canUploadOtherOwners}
              onChange={(e) =>
                setOwnerType(
                  e.target.value as "STUDENT" | "FACULTY" | "INSTITUTION"
                )
              }
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] disabled:opacity-65 px-3 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            >
              <option value="STUDENT">STUDENT</option>
              <option value="FACULTY">FACULTY</option>
              <option value="INSTITUTION">INSTITUTION</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="doc-category-select"
              className="block font-mono text-[10px] uppercase text-[#60A5FA] mb-1"
            >
              Declared Document Type
            </label>
            <select
              id="doc-category-select"
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            >
              {DOC_TYPE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="rounded-xl border border-dashed border-[#3B82F6]/50 bg-[#071426]/80 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#60A5FA]">
              <UploadCloud className="w-5 h-5" />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-medium text-[#F8FAFC] truncate">
                {selectedFile
                  ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(
                      1
                    )} KB)`
                  : "Choose a file (.pdf, .docx, .txt, .jpg, .jpeg, .png — max 10 MB)"}
              </p>
              <p className="text-[11px] text-[#A9BBD1] mt-0.5">
                Uploaded document contents are quarantined and processed strictly
                as untrusted input.
              </p>
            </div>
          </div>

          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.docx,.txt,.jpg,.jpeg,.png"
            onChange={(e) => validateAndStageFile(e.target.files?.[0] ?? null)}
            aria-label="Select document file"
            className="text-xs text-[#A9BBD1] file:mr-3 file:rounded-lg file:border file:border-[#1E3A5F] file:bg-[#102440] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-[#F8FAFC] hover:file:border-[#3B82F6]/60 cursor-pointer shrink-0"
          />
        </div>

        {validationError && (
          <p className="text-xs text-red-300" role="alert">
            {validationError}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-5 text-xs text-[#A9BBD1]">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoProcess}
                onChange={(e) => setAutoProcess(e.target.checked)}
                className="rounded border-[#1E3A5F] bg-[#071426] text-[#3B82F6]"
              />
              <span>Run Extraction, OCR & Classification immediately</span>
            </label>

            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowDuplicate}
                onChange={(e) => setAllowDuplicate(e.target.checked)}
                className="rounded border-[#1E3A5F] bg-[#071426] text-[#3B82F6]"
              />
              <span>Allow duplicate SHA-256 hash</span>
            </label>
          </div>

          <button
            type="submit"
            disabled={uploading || !selectedFile}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-50 px-5 py-2.5 text-xs font-semibold text-[#F8FAFC] cursor-pointer"
          >
            {uploading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Uploading & Processing...</span>
              </>
            ) : (
              <span>Upload Document</span>
            )}
          </button>
        </div>
      </form>
    </section>
  );
}
