from boltons.fileutils import FilePerms
fp = FilePerms(user="rw", group="r", other="r")
fp.group = ""
assert int(fp) & 0o070 == 0, oct(int(fp))
