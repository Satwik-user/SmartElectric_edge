"""
Model-2 Decision Service (Optional on Edge)

Simplified version for edge deployment.
"""

import numpy as np
import logging
from typing import List, Dict
from datetime import datetime
import uuid

from app.models.schemas import (
    ApplianceReading,
    ConsumptionAnalysisResponse,
    ApplianceAttribution,
    OptimizationSuggestion,
    LoadClassification,
    ApplianceType,
    ApplianceState
)
from app.config import settings

logger = logging.getLogger(__name__)


class DecisionService:
    """
    Simplified decision service for edge deployment.
    
    Uses rule-based logic instead of heavy ML model.
    """
    
    def __init__(self, *args, **kwargs):
        """Initialize decision service"""
        logger.info("✅ DecisionService initialized (rule-based)")
    
    def analyze(
        self,
        historical_load: List[float],
        predicted_load: float,
        appliance_readings: List[ApplianceReading],
        timestamp: datetime
    ) -> ConsumptionAnalysisResponse:
        """
        Simplified consumption analysis using rules.
        
        Args:
            historical_load: Historical load values
            predicted_load: Predicted load
            appliance_readings: Appliance readings
            timestamp: Analysis timestamp
        
        Returns:
            ConsumptionAnalysisResponse
        """
        start_time = time.time()
        
        # Classify load
        classification, confidence = self._classify_load(predicted_load)
        
        # Calculate current load
        current_load = sum(r.power_w for r in appliance_readings) / 1000.0
        
        # Attribute consumption
        attributions = self._calculate_attributions(appliance_readings, current_load)
        
        # Generate explanation
        explanation = self._generate_explanation(
            classification, current_load, predicted_load, attributions
        )
        
        # Generate suggestions
        suggestions = self._generate_suggestions(
            classification, appliance_readings, attributions, current_load
        )
        
        inference_time = (time.time() - start_time) * 1000
        
        return ConsumptionAnalysisResponse(
            classification=classification,
            confidence=confidence,
            predicted_load_kw=predicted_load,
            current_load_kw=current_load,
            attributions=attributions,
            explanation=explanation,
            suggestions=suggestions,
            timestamp=timestamp,
            model_version="1.0.0-edge",
            inference_time_ms=inference_time
        )
    
    def _classify_load(self, load_kw: float) -> tuple:
        """Classify load using thresholds"""
        if load_kw < settings.LOAD_THRESHOLD_LOW:
            return LoadClassification.LOW, 0.95
        elif load_kw < settings.LOAD_THRESHOLD_HIGH:
            return LoadClassification.NORMAL, 0.90
        else:
            return LoadClassification.HIGH, 0.92
    
    def _calculate_attributions(
        self,
        appliance_readings: List[ApplianceReading],
        total_load: float
    ) -> List[ApplianceAttribution]:
        """Calculate appliance attributions"""
        attributions = []
        
        for reading in appliance_readings:
            contribution_kw = reading.power_w / 1000.0
            percentage = (contribution_kw / total_load * 100) if total_load > 0 else 0
            
            attribution = ApplianceAttribution(
                appliance_id=reading.appliance_id,
                appliance_name=reading.appliance_name or reading.appliance_id,
                appliance_type=reading.appliance_type,
                contribution_kw=contribution_kw,
                contribution_percentage=percentage,
                state=reading.state
            )
            attributions.append(attribution)
        
        attributions.sort(key=lambda x: x.contribution_kw, reverse=True)
        return attributions
    
    def _generate_explanation(
        self,
        classification: LoadClassification,
        current_load: float,
        predicted_load: float,
        attributions: List[ApplianceAttribution]
    ) -> str:
        """Generate explanation"""
        explanation = []
        
        if classification == LoadClassification.LOW:
            explanation.append(f"Load is LOW ({current_load:.2f} kW).")
        elif classification == LoadClassification.NORMAL:
            explanation.append(f"Load is NORMAL ({current_load:.2f} kW).")
        else:
            explanation.append(f"Load is HIGH ({current_load:.2f} kW).")
        
        if attributions:
            top = attributions[0]
            explanation.append(f"Main contributor: {top.appliance_name} ({top.contribution_percentage:.1f}%).")
        
        return " ".join(explanation)
    
    def _generate_suggestions(
        self,
        classification: LoadClassification,
        appliance_readings: List[ApplianceReading],
        attributions: List[ApplianceAttribution],
        current_load: float
    ) -> List[OptimizationSuggestion]:
        """Generate optimization suggestions"""
        suggestions = []
        
        if classification == LoadClassification.LOW:
            return suggestions
        
        # High-contribution appliances
        for reading, attribution in zip(appliance_readings, attributions):
            if reading.state != ApplianceState.OFF and attribution.contribution_percentage > 25:
                suggestion = OptimizationSuggestion(
                    suggestion_id=f"opt_{uuid.uuid4().hex[:8]}",
                    appliance_id=reading.appliance_id,
                    appliance_name=reading.appliance_name or reading.appliance_id,
                    action="reduce_usage",
                    reason=f"High consumption appliance ({attribution.contribution_percentage:.0f}%)",
                    potential_savings_kwh=0.3,
                    potential_savings_cost=0.036,
                    priority=1
                )
                suggestions.append(suggestion)
        
        return suggestions[:3]  # Top 3