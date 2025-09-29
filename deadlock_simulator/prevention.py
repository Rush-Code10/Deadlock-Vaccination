"""
Deadlock prevention engine with vaccination strategies.

This module implements the prevention engine that injects targeted prevention rules
when potential deadlocks are detected, using a "vaccination" approach to proactively
prevent deadlocks before they occur.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Callable
from enum import Enum
import time
import uuid
from .models import Process, ResourceManifest, ResourceGraph
from .analyzer import DeadlockRisk, RiskLevel, DeadlockAnalyzer


class PreventionStrategy(Enum):
    """Enumeration of available prevention strategies."""
    RESOURCE_ORDERING = "resource_ordering"
    PROCESS_DELAY = "process_delay"
    RESOURCE_PREEMPTION = "resource_preemption"
    REQUEST_MODIFICATION = "request_modification"
    TIMEOUT_INJECTION = "timeout_injection"


class RuleType(Enum):
    """Enumeration of prevention rule types."""
    ALLOCATION_CONSTRAINT = "allocation_constraint"
    REQUEST_ORDER_CHANGE = "request_order_change"
    TIMEOUT_RULE = "timeout_rule"
    PREEMPTION_RULE = "preemption_rule"
    DELAY_RULE = "delay_rule"


@dataclass
class PreventionRule:
    """
    Represents a specific prevention constraint or modification.
    
    Attributes:
        rule_id: Unique identifier for the rule
        rule_type: Type of prevention rule
        target_process: Process ID this rule applies to
        target_resource: Resource ID this rule applies to (if applicable)
        constraint: The specific constraint or modification
        priority: Rule priority (higher number = higher priority)
        expiration_time: When this rule expires (None for permanent)
        metadata: Additional rule-specific data
    """
    rule_id: str
    rule_type: RuleType
    target_process: str
    constraint: str
    target_resource: Optional[str] = None
    priority: int = 0
    expiration_time: Optional[float] = None
    metadata: Dict[str, any] = field(default_factory=dict)
    creation_time: float = field(default_factory=time.time)
    
    def is_expired(self) -> bool:
        """Check if this rule has expired."""
        if self.expiration_time is None:
            return False
        return time.time() > self.expiration_time
    
    def applies_to_process(self, process_id: str) -> bool:
        """Check if this rule applies to a specific process."""
        return self.target_process == process_id or self.target_process == "*"
    
    def applies_to_resource(self, resource_id: str) -> bool:
        """Check if this rule applies to a specific resource."""
        if self.target_resource is None:
            return True
        return self.target_resource == resource_id or self.target_resource == "*"


@dataclass
class VaccinationResult:
    """
    Result of applying vaccination to a process.
    
    Attributes:
        success: Whether vaccination was successful
        rules_applied: List of rules that were applied
        modified_process: The modified process (if any)
        prevention_strategy: Strategy used for prevention
        confidence: Confidence in the prevention effectiveness
        message: Human-readable result message
    """
    success: bool
    rules_applied: List[PreventionRule]
    modified_process: Optional[Process] = None
    prevention_strategy: Optional[PreventionStrategy] = None
    confidence: float = 0.0
    message: str = ""


class PreventionEngine:
    """
    Implements vaccination strategies and prevention rule injection.
    
    This engine analyzes deadlock risks and applies targeted prevention measures
    by modifying process behavior, resource allocation order, or system constraints
    to prevent deadlocks before they occur.
    """
    
    def __init__(self, resource_graph: ResourceGraph, analyzer: DeadlockAnalyzer):
        """
        Initialize the prevention engine.
        
        Args:
            resource_graph: The resource graph to protect
            analyzer: The deadlock analyzer for risk assessment
        """
        self.resource_graph = resource_graph
        self.analyzer = analyzer
        self.active_rules: Dict[str, PreventionRule] = {}
        self.vaccination_history: List[VaccinationResult] = []
        self.strategy_handlers: Dict[PreventionStrategy, Callable] = {
            PreventionStrategy.RESOURCE_ORDERING: self._apply_resource_ordering,
            PreventionStrategy.PROCESS_DELAY: self._apply_process_delay,
            PreventionStrategy.RESOURCE_PREEMPTION: self._apply_resource_preemption,
            PreventionStrategy.REQUEST_MODIFICATION: self._apply_request_modification,
            PreventionStrategy.TIMEOUT_INJECTION: self._apply_timeout_injection
        }
    
    def inject_prevention_rules(self, risk: DeadlockRisk) -> List[PreventionRule]:
        """
        Inject targeted prevention rules based on deadlock risk assessment.
        
        Args:
            risk: The deadlock risk assessment
            
        Returns:
            List of prevention rules that were injected
        """
        rules = []
        
        if risk.risk_level == RiskLevel.CRITICAL:
            # Apply aggressive prevention measures
            rules.extend(self._create_critical_prevention_rules(risk))
        elif risk.risk_level == RiskLevel.HIGH:
            # Apply moderate prevention measures
            rules.extend(self._create_high_risk_prevention_rules(risk))
        elif risk.risk_level == RiskLevel.MEDIUM:
            # Apply light prevention measures
            rules.extend(self._create_medium_risk_prevention_rules(risk))
        
        # Add rules to active set
        for rule in rules:
            self.active_rules[rule.rule_id] = rule
        
        return rules
    
    def apply_vaccination(self, process: Process) -> VaccinationResult:
        """
        Apply vaccination to a process to prevent deadlocks.
        
        This method analyzes the process for deadlock risk and applies
        appropriate prevention strategies to "vaccinate" it against deadlocks.
        
        Args:
            process: The process to vaccinate
            
        Returns:
            VaccinationResult indicating success and applied measures
        """
        # Analyze the risk of this process
        prediction = self.analyzer.predict_future_deadlock(process)
        
        if not prediction.prevention_needed:
            # No vaccination needed
            result = VaccinationResult(
                success=True,
                rules_applied=[],
                message="No vaccination needed - low risk process"
            )
            self.vaccination_history.append(result)
            return result
        
        # Determine the best prevention strategy
        strategy = self._select_prevention_strategy(prediction.risk)
        
        # Apply the selected strategy
        if strategy in self.strategy_handlers:
            result = self.strategy_handlers[strategy](process, prediction.risk)
            result.prevention_strategy = strategy
        else:
            result = VaccinationResult(
                success=False,
                rules_applied=[],
                message=f"Unknown prevention strategy: {strategy}"
            )
        
        # Record the vaccination attempt
        self.vaccination_history.append(result)
        
        return result
    
    def validate_resource_request(self, process: Process, resource: str) -> bool:
        """
        Validate a resource request against active prevention rules.
        
        Args:
            process: The process making the request
            resource: The resource being requested
            
        Returns:
            True if the request is allowed, False if blocked by rules
        """
        # Check all active rules that apply to this process/resource
        applicable_rules = [
            rule for rule in self.active_rules.values()
            if rule.applies_to_process(process.pid) and rule.applies_to_resource(resource)
            and not rule.is_expired()
        ]
        
        # Sort by priority (highest first)
        applicable_rules.sort(key=lambda r: r.priority, reverse=True)
        
        for rule in applicable_rules:
            if not self._evaluate_rule(rule, process, resource):
                return False
        
        return True
    
    def _create_critical_prevention_rules(self, risk: DeadlockRisk) -> List[PreventionRule]:
        """Create prevention rules for critical risk situations."""
        rules = []
        
        # Block resource requests that would complete the cycle
        if risk.predicted_cycle:
            for i, process_id in enumerate(risk.involved_processes):
                rule = PreventionRule(
                    rule_id=f"critical_block_{uuid.uuid4().hex[:8]}",
                    rule_type=RuleType.ALLOCATION_CONSTRAINT,
                    target_process=process_id,
                    constraint="block_cycle_completion",
                    priority=100,
                    expiration_time=time.time() + 30.0,  # 30 second timeout
                    metadata={"cycle": risk.predicted_cycle}
                )
                rules.append(rule)
        
        # Force resource ordering for involved processes
        for process_id in risk.involved_processes:
            rule = PreventionRule(
                rule_id=f"critical_order_{uuid.uuid4().hex[:8]}",
                rule_type=RuleType.REQUEST_ORDER_CHANGE,
                target_process=process_id,
                constraint="enforce_global_ordering",
                priority=90,
                metadata={"resources": sorted(risk.involved_resources)}
            )
            rules.append(rule)
        
        return rules
    
    def _create_high_risk_prevention_rules(self, risk: DeadlockRisk) -> List[PreventionRule]:
        """Create prevention rules for high risk situations."""
        rules = []
        
        # Add timeout rules for resource requests
        for process_id in risk.involved_processes:
            rule = PreventionRule(
                rule_id=f"high_timeout_{uuid.uuid4().hex[:8]}",
                rule_type=RuleType.TIMEOUT_RULE,
                target_process=process_id,
                constraint="timeout_5s",
                priority=70,
                metadata={"timeout_seconds": 5.0}
            )
            rules.append(rule)
        
        # Add delay rules for risky processes
        if len(risk.involved_processes) > 1:
            for i, process_id in enumerate(risk.involved_processes[1:], 1):
                rule = PreventionRule(
                    rule_id=f"high_delay_{uuid.uuid4().hex[:8]}",
                    rule_type=RuleType.DELAY_RULE,
                    target_process=process_id,
                    constraint=f"delay_{i}s",
                    priority=60,
                    metadata={"delay_seconds": i}
                )
                rules.append(rule)
        
        return rules
    
    def _create_medium_risk_prevention_rules(self, risk: DeadlockRisk) -> List[PreventionRule]:
        """Create prevention rules for medium risk situations."""
        rules = []
        
        # Add monitoring rules
        for process_id in risk.involved_processes:
            rule = PreventionRule(
                rule_id=f"medium_monitor_{uuid.uuid4().hex[:8]}",
                rule_type=RuleType.ALLOCATION_CONSTRAINT,
                target_process=process_id,
                constraint="monitor_closely",
                priority=30,
                metadata={"monitoring": True}
            )
            rules.append(rule)
        
        return rules
    
    def _select_prevention_strategy(self, risk: DeadlockRisk) -> PreventionStrategy:
        """
        Select the most appropriate prevention strategy based on risk assessment.
        
        Args:
            risk: The deadlock risk assessment
            
        Returns:
            The selected prevention strategy
        """
        if risk.risk_level == RiskLevel.CRITICAL:
            if risk.predicted_cycle:
                return PreventionStrategy.RESOURCE_ORDERING
            else:
                return PreventionStrategy.PROCESS_DELAY
        elif risk.risk_level == RiskLevel.HIGH:
            return PreventionStrategy.REQUEST_MODIFICATION
        else:
            return PreventionStrategy.TIMEOUT_INJECTION
    
    def _apply_resource_ordering(self, process: Process, risk: DeadlockRisk) -> VaccinationResult:
        """Apply resource ordering vaccination strategy."""
        # Create a modified process with ordered resource requests
        ordered_resources = sorted(process.manifest.required_resources)
        
        # Create new manifest with ordered requests
        new_manifest = ResourceManifest(
            process_id=process.pid,
            required_resources=process.manifest.required_resources.copy(),
            request_order=ordered_resources,
            hold_duration=process.manifest.hold_duration.copy(),
            priority=process.manifest.priority
        )
        
        # Create modified process
        modified_process = Process(
            pid=process.pid,
            manifest=new_manifest,
            state=process.state
        )
        
        # Create ordering rule
        rule = PreventionRule(
            rule_id=f"ordering_{uuid.uuid4().hex[:8]}",
            rule_type=RuleType.REQUEST_ORDER_CHANGE,
            target_process=process.pid,
            constraint="global_resource_ordering",
            priority=80,
            metadata={"original_order": process.manifest.request_order}
        )
        
        self.active_rules[rule.rule_id] = rule
        
        return VaccinationResult(
            success=True,
            rules_applied=[rule],
            modified_process=modified_process,
            confidence=0.9,
            message="Applied global resource ordering to prevent deadlock"
        )
    
    def _apply_process_delay(self, process: Process, risk: DeadlockRisk) -> VaccinationResult:
        """Apply process delay vaccination strategy."""
        # Calculate delay based on risk level and number of involved processes
        delay_seconds = len(risk.involved_processes) * 0.5
        
        rule = PreventionRule(
            rule_id=f"delay_{uuid.uuid4().hex[:8]}",
            rule_type=RuleType.DELAY_RULE,
            target_process=process.pid,
            constraint=f"delay_{delay_seconds}s",
            priority=70,
            metadata={"delay_seconds": delay_seconds}
        )
        
        self.active_rules[rule.rule_id] = rule
        
        return VaccinationResult(
            success=True,
            rules_applied=[rule],
            confidence=0.7,
            message=f"Applied {delay_seconds}s delay to prevent resource conflict"
        )
    
    def _apply_resource_preemption(self, process: Process, risk: DeadlockRisk) -> VaccinationResult:
        """Apply resource preemption vaccination strategy."""
        # Create preemption rules for low-priority processes
        rules = []
        
        for resource_id in risk.involved_resources:
            rule = PreventionRule(
                rule_id=f"preempt_{uuid.uuid4().hex[:8]}",
                rule_type=RuleType.PREEMPTION_RULE,
                target_process="*",
                target_resource=resource_id,
                constraint="allow_preemption",
                priority=60,
                metadata={"preempting_process": process.pid}
            )
            rules.append(rule)
            self.active_rules[rule.rule_id] = rule
        
        return VaccinationResult(
            success=True,
            rules_applied=rules,
            confidence=0.8,
            message="Enabled resource preemption to break potential deadlock"
        )
    
    def _apply_request_modification(self, process: Process, risk: DeadlockRisk) -> VaccinationResult:
        """Apply request modification vaccination strategy."""
        # Modify the process to request resources in a safer order
        # This is a simplified implementation - could be more sophisticated
        
        modified_order = process.manifest.request_order.copy()
        
        # Move high-contention resources to the end
        high_contention = [r for r in risk.involved_resources if r in modified_order]
        for resource in high_contention:
            modified_order.remove(resource)
            modified_order.append(resource)
        
        new_manifest = ResourceManifest(
            process_id=process.pid,
            required_resources=process.manifest.required_resources.copy(),
            request_order=modified_order,
            hold_duration=process.manifest.hold_duration.copy(),
            priority=process.manifest.priority
        )
        
        modified_process = Process(
            pid=process.pid,
            manifest=new_manifest,
            state=process.state
        )
        
        rule = PreventionRule(
            rule_id=f"modify_{uuid.uuid4().hex[:8]}",
            rule_type=RuleType.REQUEST_ORDER_CHANGE,
            target_process=process.pid,
            constraint="modified_request_order",
            priority=50,
            metadata={"original_order": process.manifest.request_order}
        )
        
        self.active_rules[rule.rule_id] = rule
        
        return VaccinationResult(
            success=True,
            rules_applied=[rule],
            modified_process=modified_process,
            confidence=0.6,
            message="Modified resource request order to reduce deadlock risk"
        )
    
    def _apply_timeout_injection(self, process: Process, risk: DeadlockRisk) -> VaccinationResult:
        """Apply timeout injection vaccination strategy."""
        timeout_seconds = 10.0  # Default timeout
        
        rule = PreventionRule(
            rule_id=f"timeout_{uuid.uuid4().hex[:8]}",
            rule_type=RuleType.TIMEOUT_RULE,
            target_process=process.pid,
            constraint=f"timeout_{timeout_seconds}s",
            priority=40,
            metadata={"timeout_seconds": timeout_seconds}
        )
        
        self.active_rules[rule.rule_id] = rule
        
        return VaccinationResult(
            success=True,
            rules_applied=[rule],
            confidence=0.5,
            message=f"Added {timeout_seconds}s timeout to prevent indefinite waiting"
        )
    
    def _evaluate_rule(self, rule: PreventionRule, process: Process, resource: str) -> bool:
        """
        Evaluate whether a rule allows a specific resource request.
        
        Args:
            rule: The rule to evaluate
            process: The process making the request
            resource: The resource being requested
            
        Returns:
            True if the request is allowed, False if blocked
        """
        if rule.rule_type == RuleType.ALLOCATION_CONSTRAINT:
            if rule.constraint == "block_cycle_completion":
                # Check if this request would complete a cycle
                cycle = rule.metadata.get("cycle", [])
                return not (process.pid in cycle and resource in cycle)
            elif rule.constraint == "monitor_closely":
                # Monitoring rules don't block, just log
                return True
        
        elif rule.rule_type == RuleType.TIMEOUT_RULE:
            # Timeout rules don't block immediately, they set timeouts
            return True
        
        elif rule.rule_type == RuleType.DELAY_RULE:
            # Check if delay period has passed
            delay_seconds = rule.metadata.get("delay_seconds", 0)
            elapsed = time.time() - rule.creation_time
            return elapsed >= delay_seconds
        
        # Default: allow the request
        return True
    
    def cleanup_expired_rules(self):
        """Remove expired rules from the active set."""
        expired_rules = [
            rule_id for rule_id, rule in self.active_rules.items()
            if rule.is_expired()
        ]
        
        for rule_id in expired_rules:
            del self.active_rules[rule_id]
    
    def get_active_rules_for_process(self, process_id: str) -> List[PreventionRule]:
        """Get all active rules that apply to a specific process."""
        return [
            rule for rule in self.active_rules.values()
            if rule.applies_to_process(process_id) and not rule.is_expired()
        ]
    
    def get_prevention_statistics(self) -> Dict[str, any]:
        """Get statistics about prevention engine performance."""
        successful_vaccinations = len([v for v in self.vaccination_history if v.success])
        
        return {
            'total_vaccinations': len(self.vaccination_history),
            'successful_vaccinations': successful_vaccinations,
            'success_rate': successful_vaccinations / len(self.vaccination_history) if self.vaccination_history else 0,
            'active_rules': len(self.active_rules),
            'rules_by_type': {
                rule_type.value: len([r for r in self.active_rules.values() if r.rule_type == rule_type])
                for rule_type in RuleType
            }
        }