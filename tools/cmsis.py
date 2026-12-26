Import("env")
from os.path import join
p = env.PioPlatform()
if "framework-cmsis-dsp" not in p.packages:
    original = p.get_package_dir
    def resolve(name):
        if name == "framework-cmsis-dsp":
            return join(original("framework-cmsis"), "CMSIS", "DSP")
        return original(name)
    p.get_package_dir = resolve
