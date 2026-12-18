export interface FeatureSchemaDescription {
  label: string;
  group: string;
  description: string;
  known: boolean;
}

const FEATURE_CATALOG: Record<string, Omit<FeatureSchemaDescription, 'known'>> = {
  // Commit characteristics
  files_changed: {
    label: 'File Count (Changed Files)',
    group: 'Commit Size',
    description: 'Number of files modified in the commit.',
  },
  lines_added: {
    label: 'Lines Added',
    group: 'Change Size',
    description: 'Total lines inserted across all changed files in this commit.',
  },
  lines_deleted: {
    label: 'Lines Deleted',
    group: 'Change Size',
    description: 'Total lines removed across all changed files in this commit.',
  },
  total_churn: {
    label: 'Total Code Churn',
    group: 'Code Churn',
    description: 'Amount of code changed (total lines added plus lines deleted in the commit).',
  },
  avg_churn_per_file: {
    label: 'Average Churn per File',
    group: 'Code Churn',
    description: 'Mean lines added and deleted per modified file.',
  },
  max_file_churn: {
    label: 'Max Single-File Churn',
    group: 'Code Churn',
    description: 'Largest line churn concentrated in any single touched file.',
  },
  files_added: {
    label: 'Files Added',
    group: 'Commit Size',
    description: 'Count of newly created files included in the commit.',
  },
  files_modified: {
    label: 'Files Modified',
    group: 'Commit Size',
    description: 'Count of existing files edited in the commit.',
  },
  files_deleted: {
    label: 'Files Deleted',
    group: 'Commit Size',
    description: 'Count of existing files removed in the commit.',
  },
  files_renamed: {
    label: 'Files Renamed',
    group: 'Commit Size',
    description: 'Count of renamed files tracked in the commit.',
  },
  directories_affected: {
    label: 'Directories Affected',
    group: 'Change Spread',
    description: 'Number of distinct parent directories touched by the commit.',
  },
  extensions_affected: {
    label: 'File Types Affected',
    group: 'Change Spread',
    description: 'Number of distinct file extensions modified in the commit.',
  },
  msg_length: {
    label: 'Commit Message Length',
    group: 'Commit Metadata',
    description: 'Character length of the commit message written when the change was authored.',
  },
  msg_word_count: {
    label: 'Commit Message Words',
    group: 'Commit Metadata',
    description: 'Whitespace-separated word count in the commit message.',
  },
  msg_has_fix_token: {
    label: 'Fix Keyword Indicator',
    group: 'Commit Metadata',
    description: 'Indicator that the commit message references terms such as fix, bug, hotfix, patch, or regression.',
  },
  msg_has_feat_token: {
    label: 'Feature Keyword Indicator',
    group: 'Commit Metadata',
    description: 'Indicator that the commit message includes feat, feature, add, or implement keywords.',
  },
  msg_has_refactor_token: {
    label: 'Refactor Keyword Indicator',
    group: 'Commit Metadata',
    description: 'Indicator that the commit message references refactor, cleanup, typing, lint, or formatting.',
  },
  msg_has_docs_token: {
    label: 'Docs Keyword Indicator',
    group: 'Commit Metadata',
    description: 'Indicator that the commit message references docs, readme, or typo updates.',
  },
  msg_has_test_token: {
    label: 'Test Keyword Indicator',
    group: 'Commit Metadata',
    description: 'Indicator that the commit message references test, pytest, or coverage changes.',
  },
  is_merge_commit: {
    label: 'Merge Commit Flag',
    group: 'Commit Topology',
    description: 'Whether the commit merges more than one parent Git revision.',
  },
  num_parents: {
    label: 'Parent Commit Count',
    group: 'Commit Topology',
    description: 'Number of immediate Git parent commits referenced by this change.',
  },

  // Developer history
  author_prev_commit_count: {
    label: 'Author Prior Commits',
    group: 'Developer History',
    description: 'Prior commits by the same author recorded strictly before this commit.',
  },
  author_prev_bug_inducing_count: {
    label: 'Author Prior Defect History',
    group: 'Developer History',
    description: 'Prior bug-inducing commits by the author whose confirming fix occurred before this commit.',
  },
  author_prev_commits_30d: {
    label: 'Author Commits (Last 30d)',
    group: 'Developer History',
    description: 'Prior commits by the same author during the 30 days preceding this commit.',
  },
  author_prev_commit_freq_per_day: {
    label: 'Author Commit Frequency',
    group: 'Developer History',
    description: 'Historical commits per day over the author’s prior tenure in the repository.',
  },
  author_days_since_prev_commit: {
    label: 'Days Since Author Last Commit',
    group: 'Developer History',
    description: 'Elapsed days since the author’s preceding commit (null for a first-time contributor).',
  },
  author_prev_modified_files_count: {
    label: 'Author Prior Touched Files',
    group: 'Developer History',
    description: 'Distinct file paths previously edited by the author before this commit.',
  },
  changed_files_distinct_prev_contributors: {
    label: 'Distinct Prior File Contributors',
    group: 'Developer History',
    description: 'Number of unique developers who previously modified the commit’s changed files.',
  },

  // File history
  file_prev_changes_sum: {
    label: 'Prior File Revisions (Sum)',
    group: 'File History',
    description: 'Total prior commits touching the modified files before this change.',
  },
  file_prev_changes_mean: {
    label: 'Prior File Revisions (Mean)',
    group: 'File History',
    description: 'Average number of historical commits per touched file.',
  },
  file_prev_changes_max: {
    label: 'Prior File Revisions (Max)',
    group: 'File History',
    description: 'Highest prior revision count among the commit’s changed files.',
  },
  file_prev_bug_inducing_sum: {
    label: 'Prior Defect-Linked File Edits (Sum)',
    group: 'File History',
    description: 'Total prior bug-inducing edits on the modified files confirmed strictly before this commit.',
  },
  file_prev_bug_inducing_max: {
    label: 'Prior Defect-Linked File Edits (Max)',
    group: 'File History',
    description: 'Maximum prior confirmed bug-inducing edits on any file in the commit.',
  },
  file_days_since_last_mod_min: {
    label: 'Min Days Since File Last Edited',
    group: 'File History',
    description: 'Shortest time elapsed since a modified file was last updated (null if all files are new).',
  },
  file_days_since_last_mod_mean: {
    label: 'Mean Days Since File Last Edited',
    group: 'File History',
    description: 'Average time elapsed since existing touched files were last edited.',
  },
  file_prev_authors_mean: {
    label: 'Prior File Authors (Mean)',
    group: 'File History',
    description: 'Average count of distinct prior contributors per touched file.',
  },
  file_prev_authors_max: {
    label: 'Prior File Authors (Max)',
    group: 'File History',
    description: 'Largest number of distinct prior contributors on any file touched by the commit.',
  },
  file_hist_churn_sum: {
    label: 'Historical File Churn (Sum)',
    group: 'File History',
    description: 'Cumulative prior code churn across the modified files before this commit.',
  },
  file_hist_churn_mean: {
    label: 'Historical File Churn (Mean)',
    group: 'File History',
    description: 'Average cumulative historical code churn per modified file.',
  },
  file_hist_churn_max: {
    label: 'Historical File Churn (Max)',
    group: 'File History',
    description: 'Largest cumulative historical churn among files touched by the commit.',
  },
  file_hist_avg_churn_mean: {
    label: 'Historical Avg Churn per Edit (Mean)',
    group: 'File History',
    description: 'Mean historical average churn per change on touched files (null when files have no prior history).',
  },
  file_hist_avg_churn_max: {
    label: 'Historical Avg Churn per Edit (Max)',
    group: 'File History',
    description: 'Max historical average churn per change across touched files.',
  },
  file_hist_change_freq_30d_sum: {
    label: 'Recent 30d File Modifications (Sum)',
    group: 'File History',
    description: 'Total modifications across the changed files during the prior 30 days.',
  },
  file_hist_change_freq_30d_max: {
    label: 'Recent 30d File Modifications (Max)',
    group: 'File History',
    description: 'Highest recent 30-day modification count among touched files.',
  },
  file_prior_bug_fix_sum: {
    label: 'Prior Bug-Fix Touches (Sum)',
    group: 'File History',
    description: 'Total prior verified bug-fix commits that modified the same files.',
  },
  file_prior_bug_fix_max: {
    label: 'Prior Bug-Fix Touches (Max)',
    group: 'File History',
    description: 'Max prior verified bug-fix commits touching any file in this change.',
  },

  // Entropy
  file_change_entropy: {
    label: 'File Change Dispersion Entropy',
    group: 'Change Entropy',
    description: 'Normalized Shannon entropy [0–1] measuring how evenly churn spreads across modified files.',
  },
  directory_change_entropy: {
    label: 'Directory Dispersion Entropy',
    group: 'Change Entropy',
    description: 'Normalized Shannon entropy [0–1] measuring how evenly churn spreads across directories.',
  },
  developer_change_entropy: {
    label: 'Developer File Dispersion Entropy',
    group: 'Change Entropy',
    description: 'Normalized Shannon entropy [0–1] across the author’s prior file edit history.',
  },

  // AST complexity (Python pre-commit parent blobs)
  ast_py_files_analyzed: {
    label: 'Python Files AST-Analyzed',
    group: 'Code Complexity',
    description: 'Number of pre-existing Python files in the commit inspected via parent AST parsing.',
  },
  ast_unsupported_or_new_files: {
    label: 'Non-AST / New Files Skipped',
    group: 'Code Complexity',
    description: 'Number of non-Python, binary, or brand-new files skipped during parent Python AST analysis.',
  },
  ast_parse_errors: {
    label: 'AST Syntax Parse Errors',
    group: 'Code Complexity',
    description: 'Count of pre-commit Python file snapshots that could not be parsed by Python AST.',
  },
  ast_function_count_sum: {
    label: 'Function Count (AST Sum)',
    group: 'Code Complexity',
    description: 'Total functions in pre-commit Python files (null when no pre-existing Python files were analyzed).',
  },
  ast_class_count_sum: {
    label: 'Class Count (AST Sum)',
    group: 'Code Complexity',
    description: 'Total classes in pre-commit Python files (null when no Python AST files were parsed).',
  },
  ast_max_nesting_depth_max: {
    label: 'Max Nesting Depth (AST)',
    group: 'Code Complexity',
    description: 'Maximum block nesting depth observed across pre-commit Python AST files.',
  },
  ast_avg_function_length_mean: {
    label: 'Mean Function Length (AST)',
    group: 'Code Complexity',
    description: 'Average line length of Python functions in pre-commit files (null if 0 functions or 0 .py files).',
  },
  ast_max_function_length_max: {
    label: 'Max Function Length (AST)',
    group: 'Code Complexity',
    description: 'Line length of the longest function across pre-commit Python AST files.',
  },
  ast_conditional_count_sum: {
    label: 'Conditional Branches (AST Sum)',
    group: 'Code Complexity',
    description: 'Total If / IfExp branching expressions across pre-commit Python files.',
  },
  ast_loop_count_sum: {
    label: 'Loop Constructs (AST Sum)',
    group: 'Code Complexity',
    description: 'Total For / AsyncFor / While loop nodes across pre-commit Python files.',
  },
  ast_exception_handling_count_sum: {
    label: 'Exception Blocks (AST Sum)',
    group: 'Code Complexity',
    description: 'Total Try / ExceptHandler / Raise exception-handling nodes across pre-commit Python files.',
  },
  ast_import_count_sum: {
    label: 'Import Statements (AST Sum)',
    group: 'Code Complexity',
    description: 'Total Import and ImportFrom statements across pre-commit Python AST files.',
  },

  // Temporal
  commit_hour_utc: {
    label: 'Commit Hour (UTC)',
    group: 'Temporal Context',
    description: 'Hour of the day in UTC [0–23] when the commit was authored.',
  },
  commit_day_of_week: {
    label: 'Day of Week (UTC)',
    group: 'Temporal Context',
    description: 'Day of the week in UTC [0=Monday..6=Sunday] when the commit was authored.',
  },
  is_weekend: {
    label: 'Weekend Commit Flag',
    group: 'Temporal Context',
    description: 'Indicator equal to 1 when the commit was authored on Saturday or Sunday (UTC).',
  },
  days_since_prev_repo_commit: {
    label: 'Days Since Previous Repo Commit',
    group: 'Temporal Context',
    description: 'Days elapsed since the repository’s preceding commit (null for the earliest commit).',
  },
  repo_hist_commit_count: {
    label: 'Prior Repository Commits',
    group: 'Temporal Context',
    description: 'Total prior commits in repository history strictly before this commit.',
  },
  repo_hist_commits_7d: {
    label: 'Repository Commits (Last 7d)',
    group: 'Temporal Context',
    description: 'Number of repository commits recorded during the prior 7 days.',
  },
  repo_hist_commits_30d: {
    label: 'Repository Commits (Last 30d)',
    group: 'Temporal Context',
    description: 'Number of repository commits recorded during the prior 30 days.',
  },
};

export function getFeatureDescription(featureName: string): FeatureSchemaDescription {
  const clean = featureName.trim();
  const entry = FEATURE_CATALOG[clean];
  if (entry) {
    return { ...entry, known: true };
  }
  return {
    label: clean || 'Unknown feature',
    group: 'Unlisted Feature',
    description:
      'Description unavailable: this identifier is not documented in the 68-feature baseline schema.',
    known: false,
  };
}
