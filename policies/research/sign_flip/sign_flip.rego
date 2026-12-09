# METADATA
# title: research_sign_flip
# description: A sign-flip permutation test is exchangeable only when whole users are flipped (A.234).
package research.sign_flip

import rego.v1

evidence := input.sign_flip

# METADATA
# title: The sign-flip evidence must be supplied
# custom:
#   code: ERR_SIGN_FLIP_INPUT_MISSING
deny contains denial if {
	not input.sign_flip
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "no sign-flip evidence was supplied",
	}
}

# METADATA
# title: Signs are flipped per user, never per rating
# custom:
#   code: ERR_SIGN_FLIP_RATING_LEVEL
deny contains denial if {
	evidence.unit != "user"
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("signs were flipped per %s; ratings within one user are correlated, so only whole users are exchangeable", [evidence.unit]),
	}
}
