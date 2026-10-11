

#extract ego position
"""
@dataclass
ego:
- position
- speed
- direction
- trajactory_planed
- dimensions
"""

#extract all other objects
"""
@dataclass
object:
- position
- speed
- stationary True / False
- direction
- dimensions
- lane
- trajectory_planed
- class_confidence
- is_in_ego_path: None / True / False
"""

#ego_path
"""
@dataclass
ego_path:
- angel
- max_radius
"""

#lanes
"""
@dataclass
lanes:
- num_detected_lanes
- x_coordinates
- y_coordinates
"""



Schritt 1: 

Suche die passenden Topics aus den Ros Bags heraus und lege pro Dataclass eine Liste an mit Topics die geladen werden sollen. Diese sollen ganz oben im Skript gelistet werden.

nutze anschießend die Funktion:
scene = load_scene("scene2") um eihe Scene zu laden 

Schritt 2: 

Füge alle Listen mit Rostopics zu einer Liste zusammen und nutze die Funktion build_extractor um ein extractor aufzubauen

Nutze anschießend die Funtion ros_bag_extract() um die Daten aus dem Ros bag zu laden

results = ROS2().ros_bag_extract(
    path=scene.paths,
    extractors=llm_topic_extractor,
    start_ns=None,
    end_ns=None,
)

Schritt 3: 

Nun sollen die Dataclasses initialisiert werden. 
