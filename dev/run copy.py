from __future__ import annotations
import sys

if __name__ == "__main__" and not __package__:
    sys.path.pop(0)

import argparse
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from experiment_selection import load_scenes_from_experiment
from llm_pipeline.config import load_config
from llm_pipeline.pipeline import LLMPipeline
from datetime import datetime, timezone
from llm_pipeline.sample_loader import discover_samples


EXPERIMENT = PROJECT_ROOT / "experiments" / "selection" / "exp001.yaml"

# Runs Methodes: 
SAMPLES_DIR =  str | Path | None = None 
SCENE = "scene2"
EXPERIMENT = PROJECT_ROOT / "experiments" / "selection" / "exp001.yaml"

# Scene 
experiment = "exp001" # None 
scene = None  # "scene1"
SCENE_PROFILE = "profile_02"
PLOTS = True

# LLM 
models = "baseline"
RUN_MODELS = True

# General
OUTPUT_DIR = None 
SAMPLE_FOLDER = "samples"

# Configs
EXPERIMENTS = PROJECT_ROOT / "experiments" / "selections" 
LLM_PIPELINE_CONFIG = PROJECT_ROOT / "experiments" / "configs"


def latest_sample_run(scene: str) -> Path:
    """Finde den neuesten Szenenlauf mit mindestens einem vollständigen Sample.

    Args:
        scene: Szenenname, beispielsweise scene1 oder scene2.
    Returns:
        Absoluter Pfad des jüngsten passenden UTC-Zeitstempelordners.
    Raises:
        FileNotFoundError: Es gibt noch keine abgeschlossenen Samples dieser Szene.
    """
    directory = PROJECT_ROOT / "samples" / f"demo_{scene}"
    runs = {
        manifest.parent.parent
        for manifest in directory.glob("*/sample_*/manifest.json")
        if (manifest.parent / "scene.json").is_file()
    }
    if not runs:
        raise FileNotFoundError(
            f"Keine abgeschlossenen Samples für {scene} unter {directory}. "
            "Zuerst scene_pipeline/demo_scenes.py für diese Szene ausführen "
            "oder einen bestehenden Sample-Ordner mit --samples angeben."
        )
    return max(runs, key=lambda path: path.name)



def run_one_scene(
        scene: str, 
        type: str, 
    ) -> Path:

    from contextlib import closing
    from scene_pipeline import PipelineConfig, SampleWriter, ScenePipeline, TimeFrame
    from scene_pipeline.config import AnalysisConfig, StoppedVehicleConfig, QueueConfig

     # define sample output folder:
    if OUTPUT_DIR is None:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        output_dir = (
            PROJECT_ROOT / SAMPLE_FOLDER / f"{type}" / f"{scene}" / run_id
        )
    output_dir = Path(
        OUTPUT_DIR if OUTPUT_DIR is not None else output_dir
    ).expanduser().resolve()

    # define scene configs manually: 
    if not SCENE_PROFILE:

        config = PipelineConfig(
            timeframe=TimeFrame(),
            observation_duration_s=5.0,
            max_age_s=0.5,
            history_s=60,
            rearm_duration_s=1,
            tick_s=0.1,
            camera_topic="/edgar/sensor/camera/basler/fron",
            camera_info_topic="/edgar/sensor/camera/basler/fron",
            camera_max_age_s=0.5,
            require_camera=True,
            stopped=StoppedVehicleConfig(
                opening_angle_deg=30,
                radius_m=40,
                min_distance_m=1,
                max_stationary_speed_mps=0.3,
                min_stationary_duration_s=1,
                min_vehicle_count=1,
                require_corridor_overlap=True,
            ),
            queue=QueueConfig(
                enabled=False,
                min_following_vehicle_count=2,
                max_longitudinal_gap_m=15,
                lateral_tolerance_m=1.5,
                max_speed_mps=0.5,
            ),
            analysis=AnalysisConfig(
                opening_angle_deg=100,
                radius_m=60,
                corridor_half_width_m=1.5,
                horizon_s=5,
                ego_length_m=4.8,
                ego_width_m=2,
                maneuver_context_radius_m=30.0,
            ),
        )

    else:
        config = load_config(
            Path(__file__).resolve().parent / "params" / f"{SCENE_PROFILE}.yml"
        )

    pipeline = ScenePipeline(config, plots=PLOTS)
    writer = SampleWriter(output_dir)
    scenes_file = PROJECT_ROOT / "scenes" / "scenes.yml"

    print(
        f"Starte {scene}: Beobachtungsdauer {config.observation_duration_s:g} Sekunden.",
        flush=True,
    )
    print(f"Ausgabe: {output_dir}", flush=True)
    started = perf_counter()
    sample_count = 0

    with closing(pipeline.iter_samples(scene, config_path=scenes_file)) as samples:
        for sample in samples:
            sample_path = writer.write(sample)
            sample_count += 1
            print(f"Sample {sample_count} gespeichert: {sample_path}", flush=True)

    writer.write_events(pipeline.events)
    print(
        f"Fertig: {pipeline.message_count} Nachrichten, {sample_count} Samples, "
        f"{perf_counter() - started:.1f} Sekunden Laufzeit.",
        flush=True,
    )
    print(f"Ereignisprotokoll: {output_dir / 'events.jsonl'}", flush=True)
    return output_dir







def main(
        run_scenes_pipeline: bool, 
        scene: str | None = None, 
        experiment: str | None = None, 
        sample_dir: str | Path | None = None, 
        perpare=bool, 
        models=str | None = None , 
    ):

    # Load Scenes: 
    if experiment is not None: 
        scenes_dict = load_scenes_from_experiment(
            path=EXPERIMENTS, 
            experiment=experiment
            ) 
    elif scene is not None: 
        [scenes] = scene

    else: 
        print("error no scenes or experiement selected")

    # Create new Scene Samples 
    if run_scenes_pipeline:

        outputs = []
        for type, scene in scenes_dict.items():
            output_dir = run_one_scene(
                scene=scene, 
                type=type
            )
            outputs.append(output_dir)

    # Run LLM Pipeline
    if perpare or models is not None:

        # Load Samples 
        if scene is not None: 
            try: 
                [selected_dir] = latest_sample_run(scene)

        elif experiment is not None: 
            try: 

                selected_dir = []
                for type, scene in scenes_dict.items():
                    selected_dir.append(latest_sample_run(scene))

                # check if scene.json & manifest.json for seleted sample exists
        
        elif sample_dir is not None: 
            [sample_dir] = sample_dir

    
        samples = discover_samples(selected_dir)


        # LLM Pipeline
        llm_pipeline_config_path = Path(LLM_PIPELINE_CONFIG / f"{models}" / ".ymal").expanduser().resolve()
        llm_pipeline_config = load_config(llm_pipeline_config_path)
        pipeline = LLMPipeline(llm_pipeline_config)

        # Run
        started = perf_counter()
        pipeline.run(
            sample_directories=samples, 
            run_models=False if perpare else True, 
            run_id=None, 
        )



        print(f"Samples aus: {selected_dir}", flush=True)
        print(f"Experiment-Konfiguration: {selected_config}", flush=True)
        print(
            f"{len(samples)} Samples, {len(config.variants)} Promptvarianten.",
            flush=True,
        )
    
        mode = "Modellläufe aktiviert" if execute_models else "Nur Prompts und Reviews"
        print(f"Modus: {mode}", flush=True)
    
        started = perf_counter()
        outputs = pipeline.run(samples, run_models=execute_models)
    
        for output in outputs:
            print(f"LLM-Lauf: {output}", flush=True)
            print(f"Review: {output / 'review.md'}", flush=True)
        print(
            f"Verarbeitung abgeschlossen: {len(outputs)} LLM-Läufe, "
            f"{perf_counter() - started:.1f} Sekunden. "
            "Den Ausführungsstatus zeigt completed.json im jeweiligen Laufordner.",
            flush=True,
        )
        return outputs

  









        


    elif run_scenes_pipeline and scene is not None: 





    # run scene pipeline on one scene or one experiment
    if scene or experiment is not None: 
        outputs = scene_runner(
            scene=scene, 
            experiment=experiment
        )

    llm_pipeline_config_path = Path(LLM_PIPELINE_CONFIG).expanduser().resolve()
    llm_pipeline_config = load_config(llm_pipeline_config_path)
    pipeline = LLMPipeline(llm_pipeline_config)

    

    # run sample from scenes: 

    if run_experiment is not None: 
        scenes = load_selected_scenes(
            path=EXPERIMENTS, 
            experiment=experiment
            )

    elif run_scene is not None: 
        [scenes] = scene


    if run_models: 






    # run llm pipeline 
    if run_models: 
        pipeline.run(
            sample_directories=samples, 
            run_models=False if prepare_only else True 
            )
        

        
    



    # run models


    llm_pipeline_config_path = Path(LLM_PIPELINE_CONFIG).expanduser().resolve()
    llm_pipeline_config = load_config(llm_pipeline_config_path)
    pipeline = LLMPipeline(llm_pipeline_config)
        



    if run_llm_pipeline: 
        llm_pipeline_config_path = Path(LLM_PIPELINE_CONFIG).expanduser().resolve()
        llm_pipeline_config = load_config(llm_pipeline_config_path)
        pipeline = LLMPipeline(llm_pipeline_config)


    # if 

    elif run_models and sample is not None: 
        run_one_experiment(
            
        )


    elif run_models and scene is not None: 

        selected = latest_sample_run(scene)

    elif run_models and experiment is not None: 


    else:





if __name__ == "__main__":

    parser = argparse.ArgumentParser(description=__doc__)

    # Scenen Parser: 
    parser.add_argument(
        "--run-scene", 
        dest="run_scene", 
        default=None, 
        help="Einzelner Alias aus scenes/scenes.yml; sonst alle aus SCENE."
    )

    parser.add_argument(
        "--load-scene", 
        dest="load_scene", 
        default=None, 
        help="Einzelner Alias aus scenes/scenes.yml; sonst alle aus SCENE."
    )
    
    parser.add_argument(
        "--run-experiment", 
        dest="run_experiment", 
        default=None, 
        help="List of Scenen from experiemnt/selection/expXXX.yml"
    )

    parser.add_argument(
        "--load-experiment", 
        dest="load_expereiment", 
        default=None, 
        help="List of Scenen from experiemnt/selection/expXXX.yml"
    )

    # LLM Parser
    parser.add_argument(
        "--sample-dir", 
        dest="sample_dir", 
        default=None,
        help="List of Scenen from experiemnt/selection/expXXX.yml"
    )

    parser.add_argument(
        "--prepare", 
        dest="prepare", 
        action="store_true",
        help="List of Scenen from experiemnt/selection/expXXX.yml"
    )

    parser.add_argument(
        "--models", 
        dest="models", 
        default=None, 
        help="List of Scenen from experiemnt/selection/expXXX.yml"
    )

    args = parser.parse_args()
    
    main(
        run_scenes_pipeline = True if args.run_scenes or args.run_experiment is not None else False, 
        scene=args.run_scene or args.load_scene, 
        experiment=args.run_experiment or args.load_experiment, 
        sample_dir=args.sample_dir, 
        perpare=args.prepare, 
        models=args.models, 
        )
   

pyhton3 run.py -- load-scenes scene1 --models baseline 
pyhton3 run.py -- load-scenes scene1 --prepare 
python3 run.py -- run-experiment exp1 --models baseline 
python3 run.py -- sample --prepare
python3 rrun.py --sample --model baseline 
