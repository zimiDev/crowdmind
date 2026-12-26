"""
OASIS simulation manager
Manages parallel Twitter and Reddit dual-platform simulations
Uses preset scripts plus LLM-generated config parameters
"""

import os
import json
import shutil
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from ..config import Config
from ..utils.logger import get_logger
from ..utils.ids import InvalidIdError, safe_id_path
from ..utils.errors import PublicError, safe_error_message
from ..utils.atomic_write import write_json_atomic, write_text_atomic
from .analytics.usage import track
from .zep_entity_reader import ZepEntityReader, FilteredEntities
from .oasis_profile_generator import OasisProfileGenerator, OasisAgentProfile
from .simulation_config_generator import SimulationConfigGenerator, SimulationParameters
from ..utils.locale import t

logger = get_logger('socimorrow.simulation')


class SimulationStatus(str, Enum):
    """Simulation status"""
    CREATED = "created"
    PREPARING = "preparing"
    READY = "ready"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"      # Simulation stopped manually
    COMPLETED = "completed"  # Simulation finished naturally
    FAILED = "failed"


class PlatformType(str, Enum):
    """Platform types"""
    TWITTER = "twitter"
    REDDIT = "reddit"


@dataclass
class SimulationState:
    """Simulation state"""
    simulation_id: str
    project_id: str
    graph_id: str
    
    # Platform enablement
    enable_twitter: bool = True
    enable_reddit: bool = True
    
    # Status
    status: SimulationStatus = SimulationStatus.CREATED
    
    # Preparation-stage data
    entities_count: int = 0
    profiles_count: int = 0
    entity_types: List[str] = field(default_factory=list)
    
    # Config generation info
    profiles_generated: bool = False
    config_generated: bool = False
    config_reasoning: str = ""
    
    # Runtime data
    current_round: int = 0
    twitter_status: str = "not_started"
    reddit_status: str = "not_started"
    
    # Timestamps
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Error info
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Full state dict (internal use)"""
        return {
            "simulation_id": self.simulation_id,
            "project_id": self.project_id,
            "graph_id": self.graph_id,
            "enable_twitter": self.enable_twitter,
            "enable_reddit": self.enable_reddit,
            "status": self.status.value,
            "entities_count": self.entities_count,
            "profiles_count": self.profiles_count,
            "entity_types": self.entity_types,
            "profiles_generated": self.profiles_generated,
            "config_generated": self.config_generated,
            "config_reasoning": self.config_reasoning,
            "current_round": self.current_round,
            "twitter_status": self.twitter_status,
            "reddit_status": self.reddit_status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "error": self.error,
        }
    
    def get_default_platform(self) -> str:
        """Return the default platform based on which are enabled"""
        if self.enable_twitter and self.enable_reddit:
            return "reddit"  # Keep the original default when both are enabled
        elif self.enable_twitter:
            return "twitter"
        else:
            return "reddit"

    def to_simple_dict(self) -> Dict[str, Any]:
        """Simplified state dict (returned by the API)"""
        return {
            "simulation_id": self.simulation_id,
            "project_id": self.project_id,
            "graph_id": self.graph_id,
            "status": self.status.value,
            "entities_count": self.entities_count,
            "profiles_count": self.profiles_count,
            "entity_types": self.entity_types,
            "profiles_generated": self.profiles_generated,
            "config_generated": self.config_generated,
            "error": self.error,
        }


class SimulationManager:
    """
    Simulation manager
    
    Core functions:
    1. Read and filter entities from the Zep graph
    2. Generate OASIS Agent Profiles
    3. Use an LLM to generate simulation config parameters
    4. Prepare all files required by the preset scripts
    """
    
    # Simulation data storage directory
    SIMULATION_DATA_DIR = os.path.join(
        os.path.dirname(__file__), 
        '../../uploads/simulations'
    )
    
    def __init__(self):
        # Ensure the directory exists
        os.makedirs(self.SIMULATION_DATA_DIR, exist_ok=True)
        
        # In-memory cache of simulation states
        self._simulations: Dict[str, SimulationState] = {}
    
    def _get_simulation_dir(self, simulation_id: str, create: bool = False) -> str:
        """Get the simulation data directory"""
        sim_dir = safe_id_path(self.SIMULATION_DATA_DIR, simulation_id)
        if create:
            os.makedirs(sim_dir, exist_ok=True)
        return sim_dir
    
    def _save_simulation_state(self, state: SimulationState):
        """Save simulation state to file"""
        sim_dir = self._get_simulation_dir(state.simulation_id, create=True)
        state_file = os.path.join(sim_dir, "state.json")
        
        state.updated_at = datetime.now().isoformat()
        
        write_json_atomic(state_file, state.to_dict())
        
        self._simulations[state.simulation_id] = state
    
    def _load_simulation_state(self, simulation_id: str) -> Optional[SimulationState]:
        """Load simulation state from file"""
        if simulation_id in self._simulations:
            return self._simulations[simulation_id]
        
        try:
            sim_dir = self._get_simulation_dir(simulation_id)
        except InvalidIdError:
            return None
        state_file = os.path.join(sim_dir, "state.json")
        
        if not os.path.exists(state_file):
            return None
        
        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        
            state = SimulationState(
                simulation_id=simulation_id,
                project_id=data.get("project_id", ""),
                graph_id=data.get("graph_id", ""),
                enable_twitter=data.get("enable_twitter", True),
                enable_reddit=data.get("enable_reddit", True),
                status=SimulationStatus(data.get("status", "created")),
                entities_count=data.get("entities_count", 0),
                profiles_count=data.get("profiles_count", 0),
                entity_types=data.get("entity_types", []),
                profiles_generated=data.get("profiles_generated", False),
                config_generated=data.get("config_generated", False),
                config_reasoning=data.get("config_reasoning", ""),
                current_round=data.get("current_round", 0),
                twitter_status=data.get("twitter_status", "not_started"),
                reddit_status=data.get("reddit_status", "not_started"),
                created_at=data.get("created_at", datetime.now().isoformat()),
                updated_at=data.get("updated_at", datetime.now().isoformat()),
                error=data.get("error"),
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            logger.error("Unreadable simulation state: %s", simulation_id)
            return None
        
        self._simulations[simulation_id] = state
        return state
    
    def create_simulation(
        self,
        project_id: str,
        graph_id: str,
        enable_twitter: bool = True,
        enable_reddit: bool = True,
    ) -> SimulationState:
        """
        Create a new simulation
        
        Args:
            project_id: Project ID
            graph_id: Zep graph ID
            enable_twitter: Whether to enable the Twitter simulation
            enable_reddit: Whether to enable the Reddit simulation
            
        Returns:
            SimulationState
        """
        import uuid
        simulation_id = f"sim_{uuid.uuid4().hex[:12]}"
        
        state = SimulationState(
            simulation_id=simulation_id,
            project_id=project_id,
            graph_id=graph_id,
            enable_twitter=enable_twitter,
            enable_reddit=enable_reddit,
            status=SimulationStatus.CREATED,
        )
        
        self._save_simulation_state(state)
        logger.info(f"Created simulation: {simulation_id}, project={project_id}, graph={graph_id}")
        
        return state
    
    def prepare_simulation(
        self,
        simulation_id: str,
        simulation_requirement: str,
        document_text: str,
        defined_entity_types: Optional[List[str]] = None,
        use_llm_for_profiles: bool = True,
        progress_callback: Optional[callable] = None,
        parallel_profile_count: int = 3
    ) -> SimulationState:
        """
        Prepare the simulation environment (fully automated)
        
        Steps:
        1. Read and filter entities from the Zep graph
        2. Generate an OASIS Agent Profile for each entity (optional LLM enhancement, parallel supported)
        3. Use an LLM to generate simulation config parameters (timing, activity level, posting frequency, etc.)
        4. Save the config and Profile files
        5. Copy preset scripts to the simulation directory
        
        Args:
            simulation_id: Simulation ID
            simulation_requirement: Simulation requirement description (used by the LLM to generate config)
            document_text: Original document content (helps the LLM understand the background)
            defined_entity_types: Predefined entity types (optional)
            use_llm_for_profiles: Whether to use an LLM to generate detailed personas
            progress_callback: Progress callback (stage, progress, message)
            parallel_profile_count: Number of personas generated in parallel, default 3
            
        Returns:
            SimulationState
        """
        state = self._load_simulation_state(simulation_id)
        if not state:
            raise ValueError(f"Simulation does not exist: {simulation_id}")
        
        try:
            state.status = SimulationStatus.PREPARING
            state.error = None
            state.profiles_generated = False
            state.config_generated = False
            state.config_reasoning = ""
            self._save_simulation_state(state)
            
            sim_dir = self._get_simulation_dir(simulation_id, create=True)
            
            # ========== Stage 1: read and filter entities ==========
            if progress_callback:
                progress_callback("reading", 0, t('progress.connectingZepGraph'))
            
            reader = ZepEntityReader()
            
            if progress_callback:
                progress_callback("reading", 30, t('progress.readingNodeData'))
            
            with track("graph_read", simulation_id=simulation_id):
                filtered = reader.filter_defined_entities(
                    graph_id=state.graph_id,
                    defined_entity_types=defined_entity_types,
                    enrich_with_edges=True
                )
            
            state.entities_count = filtered.filtered_count
            state.entity_types = list(filtered.entity_types)
            
            if progress_callback:
                progress_callback(
                    "reading", 100,
                    t('progress.readingComplete', count=filtered.filtered_count),
                    current=filtered.filtered_count,
                    total=filtered.filtered_count
                )
            
            if filtered.filtered_count == 0:
                state.status = SimulationStatus.FAILED
                state.error = "No matching entities found. Check that the graph was built correctly"
                self._save_simulation_state(state)
                raise PublicError(state.error)
            
            # ========== Stage 2: generate Agent Profiles ==========
            total_entities = len(filtered.entities)
            
            if progress_callback:
                progress_callback(
                    "generating_profiles", 0,
                    t('progress.startGenerating'),
                    current=0,
                    total=total_entities
                )
            
            # Pass graph_id to enable Zep retrieval for richer context
            generator = OasisProfileGenerator(graph_id=state.graph_id)
            
            def profile_progress(current, total, msg):
                if progress_callback:
                    progress_callback(
                        "generating_profiles", 
                        int(current / total * 100), 
                        msg,
                        current=current,
                        total=total,
                        item_name=msg
                    )
            
            # Set the file path for real-time saving (prefer the Reddit JSON format)
            realtime_output_path = None
            realtime_platform = "reddit"
            if state.enable_reddit:
                realtime_output_path = os.path.join(sim_dir, "reddit_profiles.json")
                realtime_platform = "reddit"
            elif state.enable_twitter:
                realtime_output_path = os.path.join(sim_dir, "twitter_profiles.csv")
                realtime_platform = "twitter"
            
            with track("profiles", simulation_id=simulation_id):
                profiles = generator.generate_profiles_from_entities(
                    entities=filtered.entities,
                    use_llm=use_llm_for_profiles,
                    progress_callback=profile_progress,
                    graph_id=state.graph_id,  # Pass graph_id for Zep retrieval
                    parallel_count=parallel_profile_count,  # Number generated in parallel
                    realtime_output_path=realtime_output_path,  # Real-time save path
                    output_platform=realtime_platform  # Output format
                )
            
            state.profiles_count = len(profiles)
            state.profiles_generated = len(profiles) > 0
            self._save_simulation_state(state)
            
            # Save Profile files (note: Twitter uses CSV, Reddit uses JSON)
            # Reddit was already saved in real time during generation; save again to ensure completeness
            if progress_callback:
                progress_callback(
                    "generating_profiles", 95,
                    t('progress.savingProfiles'),
                    current=total_entities,
                    total=total_entities
                )
            
            if state.enable_reddit:
                generator.save_profiles(
                    profiles=profiles,
                    file_path=os.path.join(sim_dir, "reddit_profiles.json"),
                    platform="reddit"
                )
            
            if state.enable_twitter:
                # Twitter uses CSV format! OASIS requires it
                generator.save_profiles(
                    profiles=profiles,
                    file_path=os.path.join(sim_dir, "twitter_profiles.csv"),
                    platform="twitter"
                )
            
            if progress_callback:
                progress_callback(
                    "generating_profiles", 100,
                    t('progress.profilesComplete', count=len(profiles)),
                    current=len(profiles),
                    total=len(profiles)
                )
            
            # ========== Stage 3: LLM-generated simulation config ==========
            if progress_callback:
                progress_callback(
                    "generating_config", 0,
                    t('progress.analyzingRequirements'),
                    current=0,
                    total=3
                )
            
            config_generator = SimulationConfigGenerator()
            
            if progress_callback:
                progress_callback(
                    "generating_config", 30,
                    t('progress.callingLLMConfig'),
                    current=1,
                    total=3
                )
            
            with track("config", simulation_id=simulation_id):
                sim_params = config_generator.generate_config(
                    simulation_id=simulation_id,
                    project_id=state.project_id,
                    graph_id=state.graph_id,
                    simulation_requirement=simulation_requirement,
                    document_text=document_text,
                    entities=filtered.entities,
                    enable_twitter=state.enable_twitter,
                    enable_reddit=state.enable_reddit
                )
            
            if progress_callback:
                progress_callback(
                    "generating_config", 70,
                    t('progress.savingConfigFiles'),
                    current=2,
                    total=3
                )
            
            # Save the config file
            config_path = os.path.join(sim_dir, "simulation_config.json")
            profile_fallbacks = sum(
                getattr(p, "generated_by", None) == "rule_fallback" for p in profiles
            )
            if profile_fallbacks:
                sim_params.fallbacks.append(f"profiles:{profile_fallbacks}")
            write_text_atomic(config_path, sim_params.to_json())
            
            state.config_generated = True
            state.config_reasoning = sim_params.generation_reasoning
            
            if progress_callback:
                progress_callback(
                    "generating_config", 100,
                    t('progress.configComplete'),
                    current=3,
                    total=3
                )
            
            # Note: run scripts stay in backend/scripts/ and are no longer copied to the simulation directory
            # When a simulation starts, simulation_runner runs the scripts from scripts/
            
            # Update status
            state.status = SimulationStatus.READY
            self._save_simulation_state(state)
            
            logger.info(f"Simulation preparation complete: {simulation_id}, "
                       f"entities={state.entities_count}, profiles={state.profiles_count}")
            
            return state
            
        except Exception as e:
            logger.exception(f"Simulation preparation failed: {simulation_id}, error={str(e)}")
            state.status = SimulationStatus.FAILED
            state.error = safe_error_message(e, "Simulation preparation failed")
            self._save_simulation_state(state)
            raise
    
    def get_simulation(self, simulation_id: str) -> Optional[SimulationState]:
        """Get simulation state"""
        return self._load_simulation_state(simulation_id)
    
    def exists(self, simulation_id: str) -> bool:
        return os.path.isdir(self._get_simulation_dir(simulation_id))
    
    def is_busy(self, simulation_id: str) -> bool:
        """Running, finishing or preparing: not safe to delete."""
        from .simulation_runner import SimulationRunner, ACTIVE_RUNNER_STATUSES
        from .zep_graph_memory_updater import ZepGraphMemoryManager
        
        run_state = SimulationRunner.reconcile_stale(simulation_id)
        state = self._load_simulation_state(simulation_id)
        return bool(
            (run_state and run_state.runner_status in ACTIVE_RUNNER_STATUSES)
            or ZepGraphMemoryManager.get_updater(simulation_id) is not None
            or (state and state.status == SimulationStatus.PREPARING)
        )
    
    def delete_simulation(self, simulation_id: str) -> None:
        """Remove one idle simulation: its leftover process and its directory."""
        from .simulation_runner import SimulationRunner
        
        sim_dir = self._get_simulation_dir(simulation_id)
        SimulationRunner.retire_process(simulation_id)
        with SimulationRunner._finalization_lock(simulation_id):
            SimulationRunner._run_states.pop(simulation_id, None)
            self._simulations.pop(simulation_id, None)
            shutil.rmtree(sim_dir, ignore_errors=False)
        logger.info(f"Deleted simulation: {simulation_id}")
    
    def list_simulations(self, project_id: Optional[str] = None) -> List[SimulationState]:
        """List all simulations"""
        simulations = []
        
        if os.path.exists(self.SIMULATION_DATA_DIR):
            for sim_id in os.listdir(self.SIMULATION_DATA_DIR):
                # Skip hidden files (e.g. .DS_Store) and non-directory entries
                sim_path = os.path.join(self.SIMULATION_DATA_DIR, sim_id)
                if sim_id.startswith('.') or not os.path.isdir(sim_path):
                    continue
                
                state = self._load_simulation_state(sim_id)
                if state:
                    if project_id is None or state.project_id == project_id:
                        simulations.append(state)
        
        return simulations
    
    def get_profiles(self, simulation_id: str, platform: str = None) -> List[Dict[str, Any]]:
        """Get the simulation's Agent Profiles"""
        state = self._load_simulation_state(simulation_id)
        if not state:
            raise ValueError(f"Simulation does not exist: {simulation_id}")

        if platform is None:
            platform = state.get_default_platform()

        if platform not in {"twitter", "reddit"}:
            raise ValueError(f"Unsupported platform: {platform}")

        sim_dir = self._get_simulation_dir(simulation_id)
        profile_path = os.path.join(
            sim_dir,
            "twitter_profiles.csv" if platform == "twitter" else "reddit_profiles.json",
        )
        
        if not os.path.exists(profile_path):
            return []

        if platform == "twitter":
            import csv

            with open(profile_path, 'r', encoding='utf-8', newline='') as f:
                return list(csv.DictReader(f))

        with open(profile_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_simulation_config(self, simulation_id: str) -> Optional[Dict[str, Any]]:
        """Get simulation config"""
        sim_dir = self._get_simulation_dir(simulation_id)
        config_path = os.path.join(sim_dir, "simulation_config.json")
        
        if not os.path.exists(config_path):
            return None
        
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_run_instructions(self, simulation_id: str) -> Dict[str, str]:
        """Get run instructions"""
        sim_dir = self._get_simulation_dir(simulation_id)
        config_path = os.path.join(sim_dir, "simulation_config.json")
        scripts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../scripts'))
        
        return {
            "simulation_dir": sim_dir,
            "scripts_dir": scripts_dir,
            "config_file": config_path,
            "commands": {
                "twitter": f"python {scripts_dir}/run_parallel_simulation.py --config {config_path} --twitter-only",
                "reddit": f"python {scripts_dir}/run_parallel_simulation.py --config {config_path} --reddit-only",
                "parallel": f"python {scripts_dir}/run_parallel_simulation.py --config {config_path}",
            },
            "instructions": (
                f"1. Activate the conda environment: conda activate SociMorrow\n"
                f"2. Run the simulation (scripts are in {scripts_dir}):\n"
                f"   - Twitter only: python {scripts_dir}/run_parallel_simulation.py --config {config_path} --twitter-only\n"
                f"   - Reddit only: python {scripts_dir}/run_parallel_simulation.py --config {config_path} --reddit-only\n"
                f"   - Both platforms in parallel: python {scripts_dir}/run_parallel_simulation.py --config {config_path}"
            )
        }
