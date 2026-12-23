import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText, Upload } from "lucide-react";
import { FormEvent, useState } from "react";
import { api, UserMe } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/states/StandardStates";

export function DocumentsScreen({ user }: { user: UserMe }) {
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");

  const docsQuery = useQuery({
    queryKey: ["documents", user.user_id],
    queryFn: api.listDocuments,
  });

  const hhQuery = useQuery({
    queryKey: ["households", user.user_id],
    queryFn: api.listHouseholds,
  });

  const uploadMut = useMutation({
    mutationFn: () =>
      api.uploadDocument({
        title: title.trim() || "Client Statement",
        filename: `${(title.trim() || "statement").toLowerCase().replace(/\s+/g, "-")}.txt`,
        category: "statement",
        content_text: content || "Sample versioned document content",
        household_id: hhQuery.data?.[0]?.id ?? null,
      }),
    onSuccess: () => {
      setTitle("");
      setContent("");
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const handleUpload = (e: FormEvent) => {
    e.preventDefault();
    uploadMut.mutate();
  };

  const isCompliance = user.roles.includes("compliance_officer");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold">Document Vault</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Stored outside the web root with version tracking and per-download permission checks.
        </p>
      </div>

      {!isCompliance && (
        <form
          onSubmit={handleUpload}
          className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-end dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex-1">
            <label className="block text-xs font-medium">Document Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. 2026 IPS Signed Copy"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex-1">
            <label className="block text-xs font-medium">Notes / Content</label>
            <input
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Document body text..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            type="submit"
            disabled={uploadMut.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#14213D] px-4 py-2 text-xs font-medium text-white dark:bg-[#0F6E6A]"
          >
            <Upload className="h-3.5 w-3.5" />
            {uploadMut.isPending ? "Uploading..." : "Upload v1"}
          </button>
        </form>
      )}

      {docsQuery.isLoading ? (
        <LoadingState label="Loading vault..." />
      ) : docsQuery.isError ? (
        <ErrorState message={(docsQuery.error as Error).message} />
      ) : (docsQuery.data?.length ?? 0) === 0 ? (
        <EmptyState title="Vault Empty" description="Upload a document to store version 1." />
      ) : (
        <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
          {docsQuery.data?.map((doc) => (
            <div key={doc.id} className="flex items-center justify-between px-4 py-3">
              <div className="flex items-center gap-3">
                <FileText className="h-4 w-4 text-[#0F6E6A]" />
                <div>
                  <p className="text-sm font-medium">{doc.title}</p>
                  <p className="text-xs text-slate-500 capitalize">{doc.category}</p>
                </div>
              </div>
              <a
                href={`/api/v1/documents/${doc.id}/versions/1/download`}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
              >
                <Download className="h-3.5 w-3.5" /> Download v1
              </a>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
