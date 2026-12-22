import json
import os

import maya.cmds as cmds
import maya.api.OpenMaya as om
from datetime import datetime, timezone
import getpass
import tempfile

from pathlib import Path

REPO_PATH = os.environ["MAYA_REPO"]
META_EXT = "meta"

def read_json(file_path):
    with open(file_path, "r") as file_for_read:
        data = json.load(file_for_read)

    return data

def write_json(file_path, data):
    with open(file_path, "w") as file_for_write:
        json.dump(data, file_for_write, indent=4, sort_keys=False)

def get_extension_from_type(file_type):
    if file_type == "mayaAscii":
        return "ma"

    return "mb"

def get_resolved_shot_dir_path():
    return "{0}/shots".format(REPO_PATH)

def get_resolved_file_path(file_name, extension):
    if file_name:
        return "{0}/{1}/{2}.{3}".format(get_resolved_shot_dir_path(), get_base_shot_name(file_name), file_name, extension)

    return ""

def get_unresolved_file_path(file_name, extension):
    if file_name:
        return "shots/{0}/{1}.{2}".format(get_base_shot_name(file_name), file_name, extension)

    return ""

# def get_shot_version(file_name):


def save_shot(shot_name, file_type="mayaAscii"):
    shot_dir_path = get_resolved_shot_dir_path()
    if not os.path.exists(shot_dir_path):
        om.MGlobal.displayError("Shots directory does not exist: {0}".format(shot_dir_path))
        return None

    if file_type != "mayaAscii":
        file_type = "mayaBinary"

    extension = get_extension_from_type(file_type)
    version = get_new_shot_version(shot_name)
    file_name = shot_name + "_" + version

    shot_data = {
        "shot_name": shot_name,
        "version": version,
        "unresolved_path": get_unresolved_file_path(file_name, extension),
        "author": getpass.getuser(),
        "saved_at" : datetime.now(timezone.utc).isoformat()
    }

    try: 
        ref_nodes = cmds.ls(references=True) or [] #cmds.ls returns None if empty
        references = []
        for ref_node in ref_nodes:
            ref_data = {
                "ref_node": ref_node,
                "loaded": cmds.referenceQuery(ref_node, isLoaded=True)
            }

            references.append(ref_data)

        shot_data["references"] = references
    except RuntimeError as e:
        cmds.warning(f"Failed to gather scene references: {e}")
        return None


    file_path = get_resolved_file_path(file_name, extension)
    file_path2 = Path(file_path)
    
    # Create parent directories if they don't exist
    try:
        file_path2.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        cmds.warning(f"Failed to create directory for shot: {e}")
        return None

    # write Maya scene file
    try:    
        cmds.file(rename=file_path)
        cmds.file(save=True, type=file_type)
    except RuntimeError as e:
        cmds.warning(f"Failed to save scene in maya: {e}")
        return None

    #meta file handling
    meta_file_path = get_resolved_file_path(file_name, META_EXT)
    try:
        fd, tmp_path = tempfile.mkstemp(
            dir=Path(meta_file_path).parent,
            suffix=".tmp",
        )
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(shot_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())  # Force data to disk before renaming
        # Atomically replace the target file once writing succeeds
        os.replace(tmp_path, meta_file_path)
        # write_json(meta_file_path, shot_data)
    except (OSError, TypeError, ValueError) as e:
        cmds.warning(f"Failed to save scene metadata: {e}. However, scene exists at {0}".format(file_path))
        return None
    finally:
        if tmp_path is not None:
            try:
                os.remove(tmp_path)
            except FileNotFoundError:
                pass
            except OSError as e:
                cmds.warning(f"Failed to remove temporary metadata file: {e}")

    return file_path

def load_shot(file_path, loaded_ref_nodes=[], force_overwrite=False):
    if cmds.file(q=True, modified=True) and not force_overwrite:
        om.MGlobal.displayError("Current scene contains unsaved changes")
        return False

    data = read_json(file_path)
    shot_path = "{0}/{1}".format(REPO_PATH, data["unresolved_path"])

    print("Loading shot: {0}".format(data["shot_name"]))
    cmds.file(shot_path, open=True, force=force_overwrite, loadReferenceDepth="none")

    for ref_node in loaded_ref_nodes:
        print("Loading reference: {0}".format(ref_node))
        cmds.file(loadReference=ref_node)
    return True

# def get_shot_list():
#     ext = ".{0}".format(META_EXT)
#     ext_length = len(ext)

#     shot_list = []
#     # shot_dir_path = get_resolved_shot_dir_path()
#     shot_dir = Path(get_resolved_shot_dir_path())
#     if not shot_dir.exists():
#         om.MGlobal.displayError(
#             "Shots directory does not exist: {0}".format(shot_dir)
#         )
#         return []

#     return [
#         [meta_file.stem, str(meta_file)]
#         for meta_file in shot_dir.glob("*/*.meta")
#         if meta_file.is_file()
#     ]

def get_shot_list():
    shot_list = []
    shot_dir = Path(get_resolved_shot_dir_path())
    if not shot_dir.exists():
        om.MGlobal.displayError(
            "Shots directory does not exist: {0}".format(shot_dir)
        )
        return []
    shot_list = [f.name for f in shot_dir.iterdir() if f.is_dir()]
    print(shot_list)
    return shot_list

def get_all_shot_versions(shot_name):
    versions = []
    if shot_name:
        shot_dir = Path(get_resolved_shot_dir_path()) / shot_name
        for meta_file in sorted(shot_dir.glob("*.meta")):
            versions.append(meta_file.stem.rsplit("_", 1)[-1])
    print("Versions: ", versions)
    return versions

#return new version
def get_new_shot_version(shot_name):
    versions = get_all_shot_versions(shot_name)
    if len(versions) == 0:
        return "v001"
    else:
        return "v" + str(int(versions[-1][1:]) + 1).zfill(3)

def get_base_shot_name(file_name):
    return file_name.rsplit("_", 1)[0]


if __name__ == "__main__":
    print(get_new_shot_version("test_scene2"))
    # for shot in get_shot_list():
    #     print(shot)










