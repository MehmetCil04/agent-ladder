import os, tempfile
from boltons.fileutils import rotate_file
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "f.txt")
    with open(p, "w") as f: f.write("x")
    rotate_file(p, keep=1)
    assert os.listdir(d) == ["f.1.txt"], os.listdir(d)
