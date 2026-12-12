# Script documentation

Start each Python script with a short module docstring stating its purpose and
showing a runnable CLI command from the repository root. Include every required
argument; use existing saved-run paths for artifact inputs. Use header comments
for shell scripts. Explain which command produces each input or how to find it
in the catalog. Update the example whenever the CLI changes.

Use numbered comments where a script moves to a new step. Explain each VIPER
call by naming the file or function it uses and the result it produces. For
example: "Read the atlas and QC run paths" or "Run normalize_atlas and print
the saved run path." Use concrete verbs such as read, select, record, run,
and write. Keep each comment focused on one operation.

Explain why each preparation step exists and which later step uses its output.
For arrays, state what each axis represents and how the identifiers align with
the values. Distinguish selecting existing values from transforming them.
