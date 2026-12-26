"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { useAuth } from "@/components/auth/AuthContext";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { DocumentsHeader } from "./DocumentsHeader";
import { DocumentStatsGrid } from "./DocumentStatsGrid";
import { DocumentUploadSection } from "./DocumentUploadSection";
import { DocumentFiltersBar } from "./DocumentFiltersBar";
import { DocumentsTable } from "./DocumentsTable";
import { DocumentDetailsModal } from "./DocumentDetailsModal";
import {
  approvalsApi,
  documentsApi,
  getApiErrorMessage,
} from "@/lib/apiClient";
import {
  DocumentExtractionRecord,
  DocumentRecord,
  DocumentValidationRecord,
} from "@/lib/types";

function DocumentsContent() {
  const { user, hasPermission } = useAuth();
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);

  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [processingId, setProcessingId] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest">("newest");

  const [selectedDoc, setSelectedDoc] = useState<DocumentRecord | null>(null);
  const [selectedExtraction, setSelectedExtraction] =
    useState<DocumentExtractionRecord | null>(null);
  const [selectedValidation, setSelectedValidation] =
    useState<DocumentValidationRecord | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(false);

  const [notice, setNotice] = useState<{
    kind: "info" | "success" | "error";
    text: string;
  } | null>(null);

  const canUploadOtherOwners =
    user?.role !== "STUDENT" && user?.role !== "FACULTY";
  const canDelete = hasPermission("document:delete");

  const loadDocuments = useCallback(async () => {
    try {
      const res = await documentsApi.list();
      setDocuments(res.documents ?? []);
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Failed loading documents."),
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadDocuments();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadDocuments]);

  const handleRefreshDocuments = () => {
    setLoading(true);
    void loadDocuments();
  };

  const handleUpload = async (payload: {
    file: File;
    owner_id: string;
    owner_type: "STUDENT" | "FACULTY" | "INSTITUTION";
    document_type: string;
    auto_process: boolean;
    allow_duplicate: boolean;
  }) => {
    setUploading(true);
    setNotice(null);
    try {
      const res = await documentsApi.upload(payload);
      const procMsg = res.processing
        ? ` Processing status: ${res.processing.processing_status}. Validation: ${
            res.processing.validation?.validation_status || "PENDING"
          }.`
        : "";
      setNotice({
        kind: "success",
        text: `Uploaded document ${res.document_id}.${procMsg}`,
      });
      await loadDocuments();
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Document upload failed."),
      });
    } finally {
      setUploading(false);
    }
  };

  const handleProcessDocument = async (doc: DocumentRecord) => {
    setProcessingId(doc.document_id);
    setNotice(null);
    try {
      const res = await documentsApi.process(doc.document_id, true);
      setNotice({
        kind:
          res.processing_status === "OCR_UNAVAILABLE" ||
          res.processing_status === "UNREADABLE"
            ? "info"
            : "success",
        text:
          res.message ||
          `Document ${doc.document_id} status: ${res.processing_status}.`,
      });
      if (res.extraction) setSelectedExtraction(res.extraction);
      if (res.validation) setSelectedValidation(res.validation);
      await loadDocuments();
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Document processing failed."),
      });
    } finally {
      setProcessingId(null);
    }
  };

  const handleInspectDocument = async (doc: DocumentRecord) => {
    setSelectedDoc(doc);
    setSelectedExtraction(null);
    setSelectedValidation(null);
    setLoadingDetails(true);

    const [docRes, extRes, valRes] = await Promise.allSettled([
      documentsApi.getById(doc.document_id),
      documentsApi.getExtraction(doc.document_id),
      documentsApi.getValidation(doc.document_id),
    ]);

    if (docRes.status === "fulfilled" && docRes.value.document) {
      setSelectedDoc(docRes.value.document);
    }
    if (extRes.status === "fulfilled" && extRes.value.extraction) {
      setSelectedExtraction(extRes.value.extraction);
    }
    if (valRes.status === "fulfilled" && valRes.value.validation) {
      setSelectedValidation(valRes.value.validation);
    }
    setLoadingDetails(false);
  };

  const handleRequestDeleteApproval = async (doc: DocumentRecord) => {
    try {
      const cmd = `Delete document ${doc.document_id}`;
      const res = await approvalsApi.create({ command: cmd });
      setNotice({
        kind: "info",
        text: `Created approval request ${res.approval?.approval_id || ""} for "${cmd}". Have an authorized second approver approve it on /approvals.`,
      });
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Failed requesting approval."),
      });
    }
  };

  const handleDeleteDocument = async (
    doc: DocumentRecord,
    approvalId: string,
    approvalCommand: string
  ) => {
    try {
      const res = await documentsApi.delete(doc.document_id, {
        approvalId,
        approvalCommand: approvalCommand || `Delete document ${doc.document_id}`,
      });
      setNotice({
        kind: "success",
        text: res.message || `Deleted document ${doc.document_id}.`,
      });
      setSelectedDoc(null);
      await loadDocuments();
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Approved document deletion failed."),
      });
    }
  };

  const filteredDocuments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = documents.filter((doc) => {
      const name = (
        doc.original_name ||
        doc.original_filename ||
        doc.file_name ||
        ""
      ).toLowerCase();
      const cat = (
        doc.classified_category ||
        doc.document_category ||
        doc.classification?.category ||
        doc.document_type ||
        ""
      ).toLowerCase();
      const ext = (
        doc.extension ||
        doc.file_extension ||
        name.split(".").pop() ||
        ""
      )
        .replace(/^\./, "")
        .toLowerCase();

      const matchesQ =
        !q ||
        doc.document_id.toLowerCase().includes(q) ||
        name.includes(q) ||
        (doc.owner_id || "").toLowerCase().includes(q) ||
        cat.includes(q);

      const matchesStatus =
        statusFilter === "ALL" ||
        String(doc.processing_status || "").toUpperCase() === statusFilter ||
        String(doc.validation_status || "").toUpperCase() === statusFilter;

      const matchesType =
        typeFilter === "ALL" ||
        (typeFilter === "jpg"
          ? ext === "jpg" || ext === "jpeg"
          : ext === typeFilter);

      return matchesQ && matchesStatus && matchesType;
    });

    list.sort((a, b) => {
      const ta = String(a.created_at || "");
      const tb = String(b.created_at || "");
      return sortOrder === "newest" ? tb.localeCompare(ta) : ta.localeCompare(tb);
    });
    return list;
  }, [documents, searchQuery, sortOrder, statusFilter, typeFilter]);

  const stats = useMemo(() => {
    const processed = documents.filter((d) =>
      ["PROCESSED", "EXTRACTED"].includes(
        String(d.processing_status || d.status || "").toUpperCase()
      )
    ).length;
    const needsReview = documents.filter(
      (d) =>
        d.human_review_required ||
        String(d.validation_status || "").toUpperCase() === "NEEDS_REVIEW" ||
        String(d.status || "").toUpperCase() === "NEEDS_REVIEW"
    ).length;
    const issuesOrFailed = documents.filter((d) =>
      ["INVALID", "UNREADABLE", "OCR_UNAVAILABLE", "FAILED"].includes(
        String(d.validation_status || d.processing_status || "").toUpperCase()
      )
    ).length;
    return {
      total: documents.length,
      processed,
      needsReview,
      issuesOrFailed,
    };
  }, [documents]);

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setNotice({
            kind: "info",
            text: `"${label}" settings remain managed by backend policy.`,
          })
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <DocumentsHeader
          onRefresh={handleRefreshDocuments}
          refreshing={loading}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {notice && (
            <div
              role={notice.kind === "error" ? "alert" : "status"}
              className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs ${
                notice.kind === "error"
                  ? "border-red-400/40 bg-red-950/35 text-red-200"
                  : notice.kind === "success"
                  ? "border-[#3B82F6]/50 bg-[#142B49] text-[#DBEAFE]"
                  : "border-[#3B82F6]/45 bg-[#142B49] text-[#F8FAFC]"
              }`}
            >
              <div className="flex items-start gap-2.5">
                {notice.kind === "error" ? (
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-300 mt-0.5" />
                ) : notice.kind === "success" ? (
                  <CheckCircle2 className="w-4 h-4 shrink-0 text-[#60A5FA] mt-0.5" />
                ) : (
                  <Info className="w-4 h-4 shrink-0 text-[#60A5FA] mt-0.5" />
                )}
                <span>{notice.text}</span>
              </div>
              <button
                type="button"
                onClick={() => setNotice(null)}
                className="cursor-pointer opacity-80 hover:opacity-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          <DocumentStatsGrid {...stats} />

          <DocumentUploadSection
            defaultOwnerId={user?.user_id || ""}
            defaultOwnerType={
              user?.role === "FACULTY"
                ? "FACULTY"
                : user?.role === "STUDENT"
                ? "STUDENT"
                : "INSTITUTION"
            }
            canUploadOtherOwners={canUploadOtherOwners}
            uploading={uploading}
            onUpload={handleUpload}
          />

          <DocumentFiltersBar
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            statusFilter={statusFilter}
            onStatusChange={setStatusFilter}
            typeFilter={typeFilter}
            onTypeChange={setTypeFilter}
            sortOrder={sortOrder}
            onSortChange={setSortOrder}
          />

          <DocumentsTable
            documents={filteredDocuments}
            loading={loading}
            processingId={processingId}
            onInspect={(doc) => void handleInspectDocument(doc)}
            onProcess={(doc) => void handleProcessDocument(doc)}
          />
        </main>
      </div>

      <DocumentDetailsModal
        key={selectedDoc?.document_id ?? "none"}
        document={selectedDoc}
        extraction={selectedExtraction}
        validation={selectedValidation}
        loadingDetails={loadingDetails}
        canDelete={canDelete}
        onClose={() => setSelectedDoc(null)}
        onProcess={handleProcessDocument}
        onDelete={handleDeleteDocument}
        onRequestDeleteApproval={handleRequestDeleteApproval}
      />
    </div>
  );
}

export function DocumentsClient() {
  return (
    <AuthGuard requiredAnyPermissions={["document:read", "document:create", "system:admin"]}>
      <DocumentsContent />
    </AuthGuard>
  );
}
