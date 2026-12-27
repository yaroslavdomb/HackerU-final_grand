import { useState, type SubmitEvent } from "react";

import { generateTestData } from "@/api/testData";
import { AppLayout } from "@/components/AppLayout";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar";
import { requestErrorText } from "@/lib/view";

const SIDEBAR_BUTTON_CLASS = "rounded-md border border-gray-400 bg-blue-100";

// the same limits as AdminTestDataIn in backend/src/gen_test_data/schemas.py
const FIELDS = [
  { key: "users_count", label: "Users", min: 4, max: 12 },
  { key: "tasks_per_user", label: "Tasks per user", min: 5, max: 12 },
  { key: "actions_per_user", label: "Actions per user", min: 5, max: 18 }
] as const;

type FieldKey = (typeof FIELDS)[number]["key"];

function TestDataDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [values, setValues] = useState<Record<FieldKey, string>>({
    users_count: "4",
    tasks_per_user: "5",
    actions_per_user: "5"
  });
  const [shouldCleanDbBefore, setShouldCleanDbBefore] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleOpenChange(isOpen: boolean) {
    if (!isOpen) {
      setError(null);
    }
    onOpenChange(isOpen);
  }

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsLoading(true);
    setError(null);
    try {
      await generateTestData({
        users_count: Number(values.users_count),
        tasks_per_user: Number(values.tasks_per_user),
        actions_per_user: Number(values.actions_per_user),
        should_clean_db_before: shouldCleanDbBefore
      });
      handleOpenChange(false);
    } catch (err) {
      setError(requestErrorText(err, "Failed to generate test data"));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Test data generation</DialogTitle>
        </DialogHeader>
        <form id="test-data-form" className="flex flex-col gap-3" onSubmit={handleSubmit}>
          {FIELDS.map((field) => (
            <div key={field.key} className="flex flex-col gap-1">
              <Label htmlFor={field.key}>
                {field.label} ({field.min}–{field.max})
              </Label>
              <Input
                id={field.key}
                type="number"
                min={field.min}
                max={field.max}
                required
                className="bg-white"
                value={values[field.key]}
                onChange={(event) => setValues({ ...values, [field.key]: event.target.value })}
              />
            </div>
          ))}
          <div className="flex items-center gap-2">
            <input
              id="should_clean_db_before"
              type="checkbox"
              checked={shouldCleanDbBefore}
              onChange={(event) => setShouldCleanDbBefore(event.target.checked)}
            />
            <Label htmlFor="should_clean_db_before">Should clean DB before</Label>
          </div>
        </form>
        {error && (
          <p role="alert" className="text-destructive">
            {error}
          </p>
        )}
        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          <Button type="submit" form="test-data-form" disabled={isLoading}>
            Generate
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function MainPage() {
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  return (
    <AppLayout
      sidebar={
        <SidebarMenu className="gap-1">
          <SidebarMenuItem>
            <SidebarMenuButton className={SIDEBAR_BUTTON_CLASS} onClick={() => setIsDialogOpen(true)}>
              Test data generation
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      }
    >
      <h2 className="mb-2 text-lg font-medium">Welcome to Enterprise TaskFlow!</h2>
      <p>This is a dashboard with a number of options for selecting and sorting tasks</p>
      <ul className="list-inside list-disc">
        <li>
          Each task:
          <ol className="ml-6 list-inside list-decimal">
            <li>You can delete, edit or view change history of each task - see actions in the last column</li>
            <li>You can create a new task from a sidebar</li>
          </ol>
          <br />
        </li>
        <li>
          Sorting:
          <ol className="ml-6 list-inside list-decimal">
            <li>Column header that has up and down arrows allows data sorting by this column.</li>
            <li>The second sorting key is ID (for tasks) or Executed at (for activities).</li>
          </ol>
          <br />
        </li>
        <li>
          Generate test data:
          <ol className="ml-6 list-inside list-decimal">
            <li>Just click on sidebar button and fill the form</li>
            <li>Update = will add the new generated data to the existing one</li>
            <li>
              with "should clean DB before" (dangerous!)= will clean the DB and only then add the new generated data
            </li>
          </ol>
          <br />
        </li>
      </ul>
      <TestDataDialog open={isDialogOpen} onOpenChange={setIsDialogOpen} />
    </AppLayout>
  );
}
