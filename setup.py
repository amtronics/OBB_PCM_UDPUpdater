from setuptools import setup, find_packages
import platform

# build dependency list:
install_depends = ['']     # cross-platform packages

setup(
    name='pyNBUpdate',
    version='1.4.0',
    description='PCM AutoUpdate tool developed from Netburner AutoUpdate tool to make Charlie\'s job easier \r\n'
                'In his honour, this tool is called charlie2',
    author="Amin Gholamzadeh",
    author_email= "amin.gholamzadeh@balfourbeatty.com",
    url='http://gbraygitpw001:8002/amin.gholamzadeh/PCM_pyUdpUpdate',
    packages=find_packages(exclude=['test']),
    include_package_data=True,
    zip_safe=False,
    install_requires=install_depends,
    entry_points={
        'console_scripts': [
            'charlie2 = pyNBUpdate.main:main',
        ],
    }
)

# eof
