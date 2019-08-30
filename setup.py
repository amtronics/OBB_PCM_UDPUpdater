from setuptools import setup, find_packages
import platform

# build dependency list:
install_depends = ['']     # cross-platform packages

setup(
    name='pyNBUpdate',
    version='1.4.0',
    description='PCM Sticky Fudge',
    author="Amin Gholamzadeh",
    author_email= "amin.gholamzadeh@balfourbeatty.com",
    url='http://gbraygitpw001:8002/amin.gholamzadeh/PCM_pyUdpUpdate',
    packages=find_packages(exclude=['test']),
    include_package_data=True,
    zip_safe=False,
    install_requires=install_depends,
    entry_points={
        'console_scripts': [
            'nbupdate = pyNBUpdate.main:main',
        ],
    }
)

# eof
