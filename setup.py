from setuptools import setup, find_packages

setup(
    name="matplotedit",
    version="1.0.0",
    description="Save Matplotlib figures as editable .mpe desktop files.",
    long_description=open("README.md").read() if __import__("os").path.exists("README.md") else "",
    long_description_content_type="text/markdown",
    author="Tanuj Gupta",
    url="https://github.com/tanuj163/matplotedit",
    project_urls={
        "Source": "https://github.com/tanuj163/matplotedit",
        "Issues": "https://github.com/tanuj163/matplotedit/issues",
    },
    license="MIT",
    keywords=["matplotlib", "figure", "editor", "pyqt", "visualization", "matlab"],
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
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Framework :: Matplotlib",
        "Topic :: Scientific/Engineering :: Visualization",
    ],
)


