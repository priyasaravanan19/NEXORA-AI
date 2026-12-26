"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BarChart2, Edit3, FileText, Trash2 } from "lucide-react";
import {
  documentsApi,
  examinationsApi,
  facultyApi,
  getApiErrorMessage,
  researchApi,
} from "@/lib/apiClient";
import {
  DocumentRecord,
  ExamStatisticsResponse,
  ExaminationRecord,
  FacultyRecord,
  ResearchProjectRecord,
} from "@/lib/types";
import { useAuth } from "@/components/auth/AuthContext";
import {
  MODULE_PAGE_SIZE,
  ModuleNotice,
  PaginationControls,
  PendingApprovalTarget,
} from "./shared";

interface PanelCommonProps {
  onNotice: (notice: ModuleNotice) => void;
  onRequestApprovalAction: (target: PendingApprovalTarget) => void;
}

// ---------------------------------------------------------------------------
// 5. EXAMINATION MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function ExaminationModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [exams, setExams] = useState<ExaminationRecord[]>([]);
  const [stats, setStats] = useState<ExamStatisticsResponse | null>(null);
  const [studentLookupId, setStudentLookupId] = useState("");
  const [studentResultsJson, setStudentResultsJson] = useState<string | null>(
    null
  );

  const [examForm, setExamForm] = useState({
    exam_name: "",
    subject: "",
    department: "CSE",
    exam_date: "2026-06-15",
    total_marks: "100",
  });

  const [marksForm, setMarksForm] = useState({
    exam_id: "",
    student_id: "",
    marks_obtained: "85",
  });

  const loadExams = useCallback(async () => {
    try {
      const res = await examinationsApi.list();
      setExams(res.examinations ?? []);
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  }, [onNotice]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadExams();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadExams]);

  const handleCreateExam = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await examinationsApi.create({
        ...examForm,
        total_marks: Number(examForm.total_marks),
      });
      onNotice({
        kind: "success",
        text: res.message || `Created exam ${res.exam_id || ""}.`,
      });
      setExamForm({
        exam_name: "",
        subject: "",
        department: "CSE",
        exam_date: "2026-06-15",
        total_marks: "100",
      });
      await loadExams();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleRecordMarks = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await examinationsApi.recordMarks({
        exam_id: marksForm.exam_id.trim(),
        student_id: marksForm.student_id.trim(),
        marks_obtained: Number(marksForm.marks_obtained),
      });
      onNotice({
        kind: "success",
        text: res.message || "Marks recorded.",
      });
      await loadExams();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {hasPermission("examination:create") && (
          <form
            onSubmit={handleCreateExam}
            className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2.5 text-xs"
          >
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Create Examination
            </h3>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={examForm.exam_name}
                onChange={(e) =>
                  setExamForm({ ...examForm, exam_name: e.target.value })
                }
                placeholder="Exam Name (e.g. Midterm 2026)"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                required
                value={examForm.subject}
                onChange={(e) =>
                  setExamForm({ ...examForm, subject: e.target.value })
                }
                placeholder="Subject"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                required
                value={examForm.department}
                onChange={(e) =>
                  setExamForm({ ...examForm, department: e.target.value })
                }
                placeholder="Department"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                required
                value={examForm.exam_date}
                onChange={(e) =>
                  setExamForm({ ...examForm, exam_date: e.target.value })
                }
                placeholder="YYYY-MM-DD"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
            </div>
            <div className="flex gap-2">
              <input
                type="number"
                min={1}
                required
                value={examForm.total_marks}
                onChange={(e) =>
                  setExamForm({ ...examForm, total_marks: e.target.value })
                }
                placeholder="Total Marks"
                className="w-32 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <button
                type="submit"
                className="flex-1 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
              >
                Create Exam
              </button>
            </div>
          </form>
        )}

        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-[#F8FAFC]">
            Record / Update Marks & Lookup Results
          </h3>
          {hasPermission("examination:create") && (
            <form onSubmit={handleRecordMarks} className="grid grid-cols-4 gap-2">
              <input
                type="text"
                required
                value={marksForm.exam_id}
                onChange={(e) =>
                  setMarksForm({ ...marksForm, exam_id: e.target.value })
                }
                placeholder="Exam ID"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-2.5 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                required
                value={marksForm.student_id}
                onChange={(e) =>
                  setMarksForm({ ...marksForm, student_id: e.target.value })
                }
                placeholder="Student ID"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-2.5 py-2 text-[#F8FAFC]"
              />
              <input
                type="number"
                min={0}
                step={0.5}
                required
                value={marksForm.marks_obtained}
                onChange={(e) =>
                  setMarksForm({ ...marksForm, marks_obtained: e.target.value })
                }
                placeholder="Marks"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-2.5 py-2 text-[#F8FAFC]"
              />
              <button
                type="submit"
                className="rounded-xl bg-[#2563EB] px-3 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
              >
                Record
              </button>
            </form>
          )}
          <div className="flex gap-2 pt-2 border-t border-[#1E3A5F]">
            <input
              type="text"
              value={studentLookupId}
              onChange={(e) => setStudentLookupId(e.target.value)}
              placeholder="Student ID for results lookup"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <button
              type="button"
              onClick={async () => {
                if (!studentLookupId.trim()) return;
                try {
                  const res = await examinationsApi.getStudentResults(
                    studentLookupId.trim()
                  );
                  setStudentResultsJson(JSON.stringify(res, null, 2));
                } catch (err) {
                  onNotice({ kind: "error", text: getApiErrorMessage(err) });
                }
              }}
              className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-2 font-medium text-[#F8FAFC] cursor-pointer"
            >
              Get Results
            </button>
          </div>
          {studentResultsJson && (
            <pre className="max-h-24 overflow-auto rounded-lg border border-[#1E3A5F] bg-[#071426] p-2 font-mono text-[10px] text-[#93C5FD]">
              {studentResultsJson}
            </pre>
          )}
        </div>
      </div>

      {/* Exams Table */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-3 px-4">Exam ID</th>
                <th className="py-3 px-4">Name & Subject</th>
                <th className="py-3 px-4">Dept / Date</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {exams.map((ex) => (
                <tr key={ex.exam_id}>
                  <td className="py-3 px-4 font-mono text-[#60A5FA]">
                    {ex.exam_id}
                  </td>
                  <td className="py-3 px-4">
                    <div className="font-medium text-[#F8FAFC]">
                      {ex.exam_name}
                    </div>
                    <div className="text-[11px] text-[#A9BBD1]">
                      {ex.subject} · {ex.total_marks} marks
                    </div>
                  </td>
                  <td className="py-3 px-4">
                    {ex.department} · {ex.exam_date}
                  </td>
                  <td className="py-3 px-4 font-mono">
                    {ex.published ? "PUBLISHED" : ex.status || "DRAFT"}
                  </td>
                  <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const s = await examinationsApi.getStatistics(
                            ex.exam_id
                          );
                          setStats(s);
                        } catch (err) {
                          onNotice({
                            kind: "error",
                            text: getApiErrorMessage(err),
                          });
                        }
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                    >
                      <BarChart2 className="w-3 h-3 text-[#60A5FA]" />
                      <span>Stats</span>
                    </button>

                    {hasPermission("examination:update") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Publish Exam Results ${ex.exam_id}`,
                            description:
                              "Result publication requires approved backend authorization.",
                            defaultCommand: `Publish results for examination ${ex.exam_id}`,
                            confirmLabel: "Publish With Approval",
                            onExecute: async (aid, cmd) => {
                              await examinationsApi
                                .requestPublication(ex.exam_id)
                                .catch(() => null);
                              const res = await examinationsApi.publish(
                                ex.exam_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message ||
                                  `Published exam ${ex.exam_id}.`,
                              });
                              await loadExams();
                            },
                          })
                        }
                        className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] px-2 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        Publish (Gated)
                      </button>
                    )}

                    {hasPermission("examination:delete") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Delete Exam ${ex.exam_id}`,
                            description:
                              "Examination deletion requires approval.",
                            defaultCommand: `Delete examination ${ex.exam_id}`,
                            confirmLabel: "Execute Approved Delete",
                            onExecute: async (aid, cmd) => {
                              const res = await examinationsApi.delete(
                                ex.exam_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message || `Deleted exam ${ex.exam_id}.`,
                              });
                              await loadExams();
                            },
                          })
                        }
                        className="rounded-lg border border-red-400/45 bg-red-950/35 px-2 py-1 text-[11px] text-red-200 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {stats && (
        <div className="rounded-2xl border border-[#3B82F6]/45 bg-[#102440] p-4 text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-[#F8FAFC]">
              Exam Statistics: {stats.exam_id} ({stats.subject})
            </span>
            <span className="font-mono text-[#60A5FA]">
              Avg: {stats.average_percentage}% · Pass: {stats.pass_count}/
              {stats.total_students}
            </span>
          </div>
          <p className="text-[#A9BBD1]">{stats.message}</p>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 6. FACULTY MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function FacultyModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [faculty, setFaculty] = useState<FacultyRecord[]>([]);
  const [page, setPage] = useState(1);
  const [deptFilter, setDeptFilter] = useState("");
  const [desigFilter, setDesigFilter] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    email: "",
    department: "CSE",
    designation: "Assistant Professor",
    subjects: "AI, Databases",
  });

  const loadFaculty = useCallback(async () => {
    try {
      const res = await facultyApi.list({
        department: deptFilter || undefined,
        designation: desigFilter || undefined,
      });
      setFaculty(res.faculty ?? []);
      setPage(1);
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  }, [deptFilter, desigFilter, onNotice]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadFaculty();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadFaculty]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const subjectsList = form.subjects
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      if (editingId) {
        const res = await facultyApi.update(editingId, {
          name: form.name.trim(),
          email: form.email.trim(),
          department: form.department.trim(),
          designation: form.designation.trim(),
          subjects: subjectsList,
        });
        onNotice({
          kind: "success",
          text: res.message || `Updated faculty ${editingId}.`,
        });
        setEditingId(null);
      } else {
        const res = await facultyApi.create({
          name: form.name.trim(),
          email: form.email.trim(),
          department: form.department.trim(),
          designation: form.designation.trim(),
          subjects: subjectsList,
        });
        onNotice({
          kind: "success",
          text:
            res.message || `Created faculty ${res.faculty_id || form.name}.`,
        });
      }
      setForm({
        name: "",
        email: "",
        department: "CSE",
        designation: "Assistant Professor",
        subjects: "AI, Databases",
      });
      await loadFaculty();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const paged = faculty.slice(
    (page - 1) * MODULE_PAGE_SIZE,
    page * MODULE_PAGE_SIZE
  );

  return (
    <div className="space-y-5">
      {hasPermission("faculty:create") && (
        <form
          onSubmit={handleSave}
          className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs"
        >
          <input
            type="text"
            required
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="Faculty Name"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="Email"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.department}
            onChange={(e) => setForm({ ...form, department: e.target.value })}
            placeholder="Department"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.designation}
            onChange={(e) => setForm({ ...form, designation: e.target.value })}
            placeholder="Designation"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            value={form.subjects}
            onChange={(e) => setForm({ ...form, subjects: e.target.value })}
            placeholder="Subjects (comma-sep)"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <button
            type="submit"
            className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
          >
            {editingId ? "Save Faculty" : "Create Faculty"}
          </button>
        </form>
      )}

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-wrap gap-2.5 text-xs">
        <input
          type="text"
          value={deptFilter}
          onChange={(e) => setDeptFilter(e.target.value)}
          placeholder="Department filter"
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <input
          type="text"
          value={desigFilter}
          onChange={(e) => setDesigFilter(e.target.value)}
          placeholder="Designation filter"
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <button
          type="button"
          onClick={() => void loadFaculty()}
          className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
        >
          Filter
        </button>
      </div>

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Dept & Designation</th>
                <th className="py-3 px-4">Subjects</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {paged.map((fac) => (
                <tr key={fac.faculty_id}>
                  <td className="py-3 px-4 font-mono text-[#60A5FA]">
                    {fac.faculty_id}
                  </td>
                  <td className="py-3 px-4">
                    <div className="font-medium text-[#F8FAFC]">{fac.name}</div>
                    <div className="text-[11px] text-[#A9BBD1]">{fac.email}</div>
                  </td>
                  <td className="py-3 px-4">
                    {fac.department} · {fac.designation}
                  </td>
                  <td className="py-3 px-4 text-[#A9BBD1]">
                    {(fac.subjects ?? []).join(", ") || "—"}
                  </td>
                  <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                    {hasPermission("faculty:update") && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(fac.faculty_id);
                          setForm({
                            name: fac.name,
                            email: fac.email,
                            department: fac.department,
                            designation: fac.designation,
                            subjects: (fac.subjects ?? []).join(", "),
                          });
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        <Edit3 className="w-3 h-3 text-[#60A5FA]" />
                        <span>Edit</span>
                      </button>
                    )}
                    {hasPermission("faculty:delete") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Delete Faculty ${fac.faculty_id}`,
                            description:
                              "Faculty deletion requires verified approval.",
                            defaultCommand: `Delete faculty ${fac.faculty_id}`,
                            confirmLabel: "Execute Approved Delete",
                            onExecute: async (aid, cmd) => {
                              const res = await facultyApi.delete(
                                fac.faculty_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message ||
                                  `Deleted faculty ${fac.faculty_id}.`,
                              });
                              await loadFaculty();
                            },
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                      >
                        <Trash2 className="w-3 h-3" />
                        <span>Delete</span>
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationControls
          page={page}
          totalItems={faculty.length}
          onPageChange={setPage}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 7. RESEARCH MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function ResearchModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [projects, setProjects] = useState<ResearchProjectRecord[]>([]);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [form, setForm] = useState({
    title: "",
    description: "",
    department: "CSE",
    student_id: "",
    guide_id: "",
    research_area: "AI Governance",
  });

  const loadResearch = useCallback(async () => {
    try {
      const res = await researchApi.list({
        status: statusFilter || undefined,
      });
      setProjects(res.projects ?? []);
      setPage(1);
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  }, [onNotice, statusFilter]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadResearch();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadResearch]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await researchApi.create(form);
      onNotice({
        kind: "success",
        text:
          res.message ||
          `Created research project ${res.project_id || form.title}.`,
      });
      setForm({
        title: "",
        description: "",
        department: "CSE",
        student_id: "",
        guide_id: "",
        research_area: "AI Governance",
      });
      await loadResearch();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const paged = projects.slice(
    (page - 1) * MODULE_PAGE_SIZE,
    page * MODULE_PAGE_SIZE
  );

  return (
    <div className="space-y-5">
      {hasPermission("research:create") && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2.5 text-xs"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
            <input
              type="text"
              required
              minLength={3}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Project Title"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              required
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              placeholder="Department"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              required
              value={form.student_id}
              onChange={(e) => setForm({ ...form, student_id: e.target.value })}
              placeholder="Student ID"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              required
              value={form.guide_id}
              onChange={(e) => setForm({ ...form, guide_id: e.target.value })}
              placeholder="Faculty Guide ID"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
          </div>
          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              type="text"
              required
              minLength={10}
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
              placeholder="Project description (min 10 characters)"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <button
              type="submit"
              className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
            >
              Create Project
            </button>
          </div>
        </form>
      )}

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex gap-2.5 text-xs">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-1.5 text-[#F8FAFC]"
        >
          <option value="">All Project Statuses</option>
          <option value="ONGOING">ONGOING</option>
          <option value="SUBMITTED">SUBMITTED</option>
          <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
          <option value="APPROVED">APPROVED</option>
          <option value="REJECTED">REJECTED</option>
        </select>
        <button
          type="button"
          onClick={() => void loadResearch()}
          className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
        >
          Filter
        </button>
      </div>

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-3 px-4">Project ID</th>
                <th className="py-3 px-4">Title</th>
                <th className="py-3 px-4">Student / Guide</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {paged.map((proj) => (
                <tr key={proj.project_id}>
                  <td className="py-3 px-4 font-mono text-[#60A5FA]">
                    {proj.project_id}
                  </td>
                  <td className="py-3 px-4">
                    <div className="font-medium text-[#F8FAFC]">
                      {proj.title}
                    </div>
                    <div className="text-[11px] text-[#A9BBD1]">
                      {proj.department} · Progress:{" "}
                      {proj.progress_percentage ?? 0}%
                    </div>
                  </td>
                  <td className="py-3 px-4 font-mono text-[11px]">
                    {proj.student_id} / {proj.guide_id}
                  </td>
                  <td className="py-3 px-4 font-mono">{proj.status}</td>
                  <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                    {hasPermission("research:update") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Approve Research ${proj.project_id}`,
                            description:
                              "Research approval requires verified human approval.",
                            defaultCommand: `Approve research project ${proj.project_id}`,
                            confirmLabel: "Approve With Approval ID",
                            onExecute: async (aid, cmd) => {
                              await researchApi
                                .requestApproval(proj.project_id)
                                .catch(() => null);
                              const res = await researchApi.updateStatus(
                                proj.project_id,
                                "APPROVED",
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text: res.message || "Research approved.",
                              });
                              await loadResearch();
                            },
                          })
                        }
                        className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        Approve (Gated)
                      </button>
                    )}
                    {hasPermission("research:delete") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Delete Research ${proj.project_id}`,
                            description:
                              "Deleting research projects requires approval.",
                            defaultCommand: `Delete research project ${proj.project_id}`,
                            confirmLabel: "Execute Approved Delete",
                            onExecute: async (aid, cmd) => {
                              const res = await researchApi.delete(
                                proj.project_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message || "Research project deleted.",
                              });
                              await loadResearch();
                            },
                          })
                        }
                        className="rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationControls
          page={page}
          totalItems={projects.length}
          onPageChange={setPage}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 8. DOCUMENT MANAGEMENT OVERVIEW TAB (Links cleanly to /documents)
// ---------------------------------------------------------------------------

export function DocumentOverviewPanel({
  onNotice,
}: {
  onNotice: (notice: ModuleNotice) => void;
}) {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);

  useEffect(() => {
    void (async () => {
      try {
        const res = await documentsApi.list();
        setDocs(res.documents ?? []);
      } catch (err) {
        onNotice({ kind: "error", text: getApiErrorMessage(err) });
      }
    })();
  }, [onNotice]);

  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#3B82F6]/45 bg-[#142B49] text-[#60A5FA]">
            <FileText className="w-5 h-5" />
          </span>
          <div>
            <h3 className="text-base font-semibold text-[#F8FAFC]">
              Document Management & Intelligence Workspace
            </h3>
            <p className="text-xs text-[#A9BBD1]">
              {docs.length} accessible documents persisted in MongoDB Atlas. Use
              the full Document Intelligence workspace for upload, Tesseract
              OCR, Gemini classification, and validation.
            </p>
          </div>
        </div>

        <Link
          href="/documents"
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 text-xs font-semibold text-[#F8FAFC]"
        >
          <span>Open Full Document Workspace</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>
    </div>
  );
}
