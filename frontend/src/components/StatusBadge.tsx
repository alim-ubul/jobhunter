const STYLES: Record<string, string> = {
  applied: 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300',
  written_test: 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300',
  interview1: 'bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300',
  interview2: 'bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300',
  hr_round: 'bg-pink-100 text-pink-700 dark:bg-pink-950 dark:text-pink-300',
  offer: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
  rejected: 'bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300',
}

export default function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${STYLES[status] ?? 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>
      {label ?? status}
    </span>
  )
}
