"use client";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LANGUAGES, LIMITS } from "@/constants";
import { useNewReviewForm } from "@/hooks/useReviewActions";
import { Loader2 } from "lucide-react";

export default function NewReviewForm({
  projectNames,
  onSubmitted,
}: {
  projectNames: string[];
  onSubmitted: (reviewId: number) => void;
}) {
  const { form, setField, submitting, error, submit } = useNewReviewForm(onSubmitted);

  return (
    <Card className="border-line bg-surface-card/60">
      <CardHeader>
        <CardTitle>Submit code for review</CardTitle>
        <CardDescription className="text-fg-muted">
          Paste a file or snippet. The AI checks security, performance and API usage.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-2">
              <Label htmlFor="project_name">Project name</Label>
              <Input
                id="project_name"
                value={form.project_name}
                onChange={(e) => setField("project_name", e.target.value)}
                placeholder="my-api-service"
                list="project-names"
                maxLength={LIMITS.projectNameMax}
                required
                className="border-line bg-surface-sunken"
              />
              <datalist id="project-names">
                {projectNames.map((p) => <option key={p} value={p} />)}
              </datalist>
            </div>
            <div className="space-y-2">
              <Label>Language</Label>
              <Select value={form.language} onValueChange={(v) => v && setField("language", v)}>
                <SelectTrigger className="border-line bg-surface-sunken">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {LANGUAGES.map((l) => (
                    <SelectItem key={l} value={l}>
                      {l}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="file_path">File path (optional)</Label>
              <Input
                id="file_path"
                value={form.file_path}
                onChange={(e) => setField("file_path", e.target.value)}
                placeholder="src/client.py"
                maxLength={LIMITS.filePathMax}
                className="border-line bg-surface-sunken"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="source_url">Link to code (optional)</Label>
              <Input
                id="source_url"
                type="url"
                value={form.source_url}
                onChange={(e) => setField("source_url", e.target.value)}
                placeholder="https://github.com/org/repo/blob/main/src/client.py"
                pattern="https?://.+"
                maxLength={LIMITS.sourceUrlMax}
                className="border-line bg-surface-sunken"
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="code_content">Code</Label>
            <Textarea
              id="code_content"
              value={form.code_content}
              onChange={(e) => setField("code_content", e.target.value)}
              placeholder="Paste your code here..."
              required
              rows={10}
              className="border-line bg-surface-sunken font-mono text-sm"
            />
          </div>
          {error && <p className="text-body-sm text-danger-text">{error}</p>}
          <Button type="submit" disabled={submitting} className="bg-primary hover:bg-primary-hover">
            {submitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Analyzing… (can take ~30s)
              </>
            ) : (
              "Run AI review"
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
