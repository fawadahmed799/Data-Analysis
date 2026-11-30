"""Optional Azure ML SDK v2 graph builder. This script only writes local YAML.

No authentication, MLClient, job submission, resource creation, or deployment is used.
"""

import argparse
from pathlib import Path

from azure.ai.ml import Input, Output, command, dsl
from azure.ai.ml.constants import AssetTypes
from azure.ai.ml.entities import Environment

ROOT = Path(__file__).resolve().parent


def build_pipeline():
    demo_environment = Environment(
        name="synthetic-pipeline-demo-env",
        image="mcr.microsoft.com/azureml/openmpi4.1.0-ubuntu22.04",
        conda_file=str(ROOT / "azure_environment.yml"),
        description="Environment definition for the fictional synthetic pipeline example.",
    )
    generate_component = command(
        name="generate_synthetic_input",
        display_name="Generate synthetic input",
        code=str(ROOT),
        command="python azure_components/generate_data.py --output-dir ${{outputs.data}}",
        environment=demo_environment,
        outputs={"data": Output(type=AssetTypes.URI_FOLDER)},
    )
    score_component = command(
        name="prepare_pca_and_score",
        display_name="Validate, prepare, PCA and score",
        code=str(ROOT),
        command=(
            "python azure_components/prepare_score.py "
            "--input-dir ${{inputs.data}} --output-dir ${{outputs.results}}"
        ),
        environment=demo_environment,
        inputs={"data": Input(type=AssetTypes.URI_FOLDER)},
        outputs={"results": Output(type=AssetTypes.URI_FOLDER)},
    )
    merge_component = command(
        name="merge_and_report",
        display_name="Merge branches and write output",
        code=str(ROOT),
        command=(
            "python azure_components/merge_output.py "
            "--input-dir ${{inputs.results}} --output-dir ${{outputs.final}}"
        ),
        environment=demo_environment,
        inputs={"results": Input(type=AssetTypes.URI_FOLDER)},
        outputs={"final": Output(type=AssetTypes.URI_FOLDER)},
    )

    @dsl.pipeline(
        name="synthetic-ml-workflow-demo",
        description="Illustrative component graph using synthetic data; not submitted by this script.",
        default_compute="azureml:REPLACE_WITH_AUTHORIZED_COMPUTE",
    )
    def synthetic_pipeline():
        generated = generate_component()
        scored = score_component(data=generated.outputs.data)
        merged = merge_component(results=scored.outputs.results)
        return {"final_output": merged.outputs.final}

    return synthetic_pipeline()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="azure_pipeline.yml", help="Local destination for pipeline YAML")
    args = parser.parse_args()
    job = build_pipeline()
    job.dump(path=args.output)
    print(f"Wrote local pipeline specification: {args.output}")
    print("No Azure authentication or job submission was performed.")


if __name__ == "__main__":
    main()
