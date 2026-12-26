"""pseries_kit: reusable verification and presentation engine for mechanical assemblies of any kind.

    step_tree       nested STEP AP214 assemblies with colors, a mate catalog and a readable tree
    fast_verify     parallel makeability check, insertion-path check, multi-pose clash check
    assembly_video  piece-by-piece assembly animation with sound

Names are loaded on first use, so a worker process that only slices meshes never imports the CAD kernel.
"""

from importlib import import_module

_API = {
    "step_tree": ("export_hierarchical_step", "verify_step_tree", "read_step_tree"),
    "fast_verify": ("parallel_dfm_check", "check_insertion_path", "check_build_sequence", "parallel_pose_clash_check", "common_volume"),
    "_fdm": ("FdmProfile",),
    "assembly_video": ("render_piece_by_piece_video", "make_contact_sheet"),
}
_WHERE = {name: mod for mod, names in _API.items() for name in names}
__all__ = sorted(_WHERE)


def __getattr__(name: str):
    if name in _WHERE:
        return getattr(import_module(f".{_WHERE[name]}", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
