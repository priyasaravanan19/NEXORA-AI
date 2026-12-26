"use client";

import React, { useEffect, useState } from "react";
import { X, Plus, Trash2, Check } from "lucide-react";
import {
  AVAILABLE_WORKFLOW_AGENTS,
  WORKFLOW_CATEGORIES,
  WorkflowRecord,
} from "@/data/workflowsData";

export interface WorkflowFormPayload {
  name: string;
  description: string;
  category: string;
  agents: string[];
  steps: string[];
}

interface WorkflowFormModalProps {
  editingWorkflow: WorkflowRecord | null;
  onClose: () => void;
  onSubmit: (payload: WorkflowFormPayload) => void;
}

const DEFAULT_STEPS = [
  "Receive and parse workflow instruction",
  "Extract and verify source documents",
  "Assess risks and request human approval",
];

export function WorkflowFormModal({
  editingWorkflow,
  onClose,
  onSubmit,
}: WorkflowFormModalProps) {
  const [name, setName] = useState(editingWorkflow?.name ?? "");
  const [description, setDescription] = useState(
    editingWorkflow?.description ?? ""
  );
  const [category, setCategory] = useState<string>(
    editingWorkflow?.category ?? WORKFLOW_CATEGORIES[0]
  );
  const [selectedAgents, setSelectedAgents] = useState<string[]>(
    editingWorkflow?.agents ?? [
      "Natural Language Understanding Agent",
      "Workflow Planning Agent",
      "Human Approval System",
    ]
  );
  const [steps, setSteps] = useState<string[]>(
    editingWorkflow && editingWorkflow.steps.length > 0
      ? editingWorkflow.steps
      : DEFAULT_STEPS
  );
  const [newStepText, setNewStepText] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onClose]);

  const toggleAgent = (agent: string) => {
    setSelectedAgents((prev) =>
      prev.includes(agent)
        ? prev.filter((item) => item !== agent)
        : [...prev, agent]
    );
  };

  const handleAddStep = () => {
    const trimmed = newStepText.trim();
    if (!trimmed) return;
    setSteps((prev) => [...prev, trimmed]);
    setNewStepText("");
  };

  const handleUpdateStep = (idx: number, val: string) => {
    setSteps((prev) => prev.map((step, i) => (i === idx ? val : step)));
  };

  const handleRemoveStep = (idx: number) => {
    setSteps((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleanName = name.trim();
    const cleanDesc = description.trim();
    const cleanSteps = steps.map((s) => s.trim()).filter(Boolean);

    if (!cleanName) {
      setErrorMsg("Please enter a workflow name.");
      return;
    }
    if (selectedAgents.length === 0) {
      setErrorMsg("Please select at least one required AI agent.");
      return;
    }
    if (cleanSteps.length === 0) {
      setErrorMsg("Please define at least one workflow step.");
      return;
    }

    onSubmit({
      name: cleanName,
      description:
        cleanDesc ||
        "Custom multi-agent workflow configured in the NEXORA AI frontend preview.",
      category,
      agents: selectedAgents,
      steps: cleanSteps,
    });
  };

  const isEditing = Boolean(editingWorkflow);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="workflow-form-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#1E3A5F]">
          <div>
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#60A5FA]">
              {isEditing
                ? `Edit Workflow · ${editingWorkflow?.id}`
                : "New Workflow Definition (Frontend State)"}
            </span>
            <h2
              id="workflow-form-title"
              className="mt-1 text-xl font-bold text-[#F8FAFC]"
            >
              {isEditing ? "Edit Workflow" : "Create Workflow"}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleFormSubmit} className="mt-5 space-y-5">
          {errorMsg && (
            <div className="rounded-xl border border-[#60A5FA]/60 bg-[#142B49] px-4 py-2.5 text-xs text-[#DBEAFE]">
              {errorMsg}
            </div>
          )}

          {/* Workflow Name & Category */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label
                htmlFor="wf-name"
                className="block text-xs font-semibold text-[#F8FAFC] mb-1.5"
              >
                Workflow Name
              </label>
              <input
                id="wf-name"
                type="text"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  setErrorMsg(null);
                }}
                placeholder="e.g., Research Grant Review"
                className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="wf-category"
                className="block text-xs font-semibold text-[#F8FAFC] mb-1.5"
              >
                Workflow Category
              </label>
              <select
                id="wf-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-sm text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
              >
                {WORKFLOW_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Description */}
          <div>
            <label
              htmlFor="wf-description"
              className="block text-xs font-semibold text-[#F8FAFC] mb-1.5"
            >
              Description
            </label>
            <textarea
              id="wf-description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the objective, verification rules, and approval policy..."
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none resize-y"
            />
          </div>

          {/* Select Required Agents */}
          <div>
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-xs font-semibold text-[#F8FAFC]">
                Select Required Agents
              </span>
              <span className="font-mono text-[11px] text-[#60A5FA]">
                {selectedAgents.length} selected
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {AVAILABLE_WORKFLOW_AGENTS.map((agent) => {
                const checked = selectedAgents.includes(agent);
                return (
                  <button
                    key={agent}
                    type="button"
                    onClick={() => {
                      toggleAgent(agent);
                      setErrorMsg(null);
                    }}
                    className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-all cursor-pointer ${
                      checked
                        ? "border-[#3B82F6]/70 bg-[#142B49] text-[#F8FAFC]"
                        : "border-[#1E3A5F] bg-[#102440]/65 text-[#A9BBD1] hover:border-[#3B82F6]/45"
                    }`}
                  >
                    <span className="truncate font-medium">{agent}</span>
                    <span
                      className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        checked
                          ? "border-[#60A5FA] bg-[#3B82F6] text-[#F8FAFC]"
                          : "border-[#1E3A5F] bg-[#071426]"
                      }`}
                    >
                      {checked && <Check className="w-3 h-3" />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Workflow Steps */}
          <div>
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-xs font-semibold text-[#F8FAFC]">
                Workflow Steps
              </span>
              <span className="font-mono text-[11px] text-[#A9BBD1]">
                {steps.length} steps
              </span>
            </div>

            <div className="space-y-2">
              {steps.map((step, index) => (
                <div key={index} className="flex items-center gap-2">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] font-mono text-xs text-[#60A5FA]">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <input
                    type="text"
                    value={step}
                    onChange={(e) => handleUpdateStep(index, e.target.value)}
                    aria-label={`Step ${index + 1}`}
                    className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs sm:text-sm text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => handleRemoveStep(index)}
                    disabled={steps.length <= 1}
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] disabled:opacity-40 cursor-pointer"
                    aria-label={`Remove step ${index + 1}`}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>

            {/* Add Step Row */}
            <div className="mt-2.5 flex items-center gap-2">
              <input
                type="text"
                value={newStepText}
                onChange={(e) => setNewStepText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleAddStep();
                  }
                }}
                placeholder="Add another workflow step..."
                className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs sm:text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none"
              />
              <button
                type="button"
                onClick={handleAddStep}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-3.5 py-2 text-xs font-medium text-[#60A5FA] transition-colors cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                Add Step
              </button>
            </div>
          </div>

          {/* Modal Footer */}
          <div className="pt-4 border-t border-[#1E3A5F] flex flex-wrap items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2.5 text-xs sm:text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-5 py-2.5 text-xs sm:text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
            >
              {isEditing ? "Save Changes" : "Create Workflow"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
