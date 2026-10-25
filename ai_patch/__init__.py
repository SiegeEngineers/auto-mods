"""Teach AoE2 AI scripts (.per) about the extra tech copies created by the x3 / x9 tech mods.

The duplicate_techs mod appends copies of techs to the end of the DAT's tech list. AI scripts only
know the original tech IDs, so they research each tech once. This package appends rules to an AI
script that research the copies as soon as the original tech is done.
"""
