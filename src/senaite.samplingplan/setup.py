from setuptools import find_packages
from setuptools import setup

setup(
    name="senaite.samplingplan",
    version="1.0.0",
    description="Sampling Plans for SENAITE: reusable sets of samples and "
                "tests that are logged in automatically on batch creation",
    packages=find_packages("src"),
    package_dir={"": "src"},
    namespace_packages=["senaite"],
    include_package_data=True,
    zip_safe=False,
    install_requires=[
        "setuptools",
        "senaite.core",
        "archetypes.schemaextender",
    ],
    entry_points="""
    [z3c.autoinclude.plugin]
    target = plone
    """,
)
