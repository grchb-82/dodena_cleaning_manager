# Commit messages – v0.1.3

## Recommended single commit

```text
fix: isolate batch sensor state and add DODENA branding

- Publish detached snapshots of active batches to protect the persistent queue.
- Add regression tests for nested attribute mutation and snapshot isolation.
- Ship the approved robot vacuum icon and original DODENA wordmark locally.
- Include standard and high-resolution PNG assets and dark-mode wordmarks.
- Preserve dispatch logic, room mappings, entity IDs and storage format.
- Add PNG validation tests and update release documentation.
```

## Optional separate commits (fix first)

```text
fix: prevent batch sensor attributes from mutating queue state
```

```text
feat: add local integration icon and device header wordmark
```

```text
test: validate branding assets and document v0.1.3 release
```
