# METADATA
# title: merge_registry
# description: An append-only registry merges only when both sides keep its base entries, in order (A.391).
package merge.registry

import rego.v1

merge := input.registry_merge

# METADATA
# title: The registry-merge evidence must be supplied
# custom:
#   code: ERR_REGISTRY_MERGE_INPUT_MISSING
deny contains denial if {
	not input.registry_merge
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "no registry-merge evidence was supplied",
	}
}

# METADATA
# title: Both sides keep every base entry, unchanged and in order
# custom:
#   code: ERR_REGISTRY_MERGE_BASE_REWRITTEN
deny contains denial if {
	some side in ["ours", "theirs"]
	kept := [entry | some entry in merge[side]; entry in merge.base]
	kept != merge.base
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("%s changed or reordered an existing entry; an append-only registry only grows", [side]),
	}
}

# METADATA
# title: The text before the first entry changed on one side at most
# custom:
#   code: ERR_REGISTRY_MERGE_HEAD_DIVERGED
deny contains denial if {
	merge.head_diverged == true
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "both sides changed the registry's header differently",
	}
}
