from setuptools import setup, find_packages

setup(
    name="matplotedit",
    version="1.0.0",
    description="Save Matplotlib figures as editable .mpe desktop files.",
    long_description=open("README.md").read() if __import__("os").path.exists("README.md") else "",
    long_description_content_type="text/markdown",
    author="MatPlotEdit",
    python_requires=">=3.8",
    packages=find_packages(),
    install_requires=[
        "matplotlib>=3.5",
        "numpy>=1.21",
        "PyQt6>=6.5",
        "Pillow>=9.0",
    ],
    entry_points={
        "console_scripts": [
            "matplotedit=matplotedit.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Scientific/Engineering :: Visualization",
    ],
)


