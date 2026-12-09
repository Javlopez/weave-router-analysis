/*
Copyright 2026.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
*/

package v1alpha1

import (
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
)

// PostgresClusterSpec defines the desired state of PostgresCluster
// +kubebuilder:validation:XValidation:rule="self.version == oldSelf.version",message="version is immutable"
type PostgresClusterSpec struct {
	// version is the major PostgreSQL version to run.
	// +required
	// +kubebuilder:validation:Enum="16";"17"
	Version string `json:"version"`

	// instances is the number of PostgreSQL instances in the cluster.
	// +optional
	// +kubebuilder:validation:Minimum=1
	// +kubebuilder:validation:Maximum=5
	// +kubebuilder:default=1
	Instances int32 `json:"instances,omitempty"`

	// storage configures the persistent volume of each instance.
	// +required
	Storage PostgresClusterStorage `json:"storage"`
}

// PostgresClusterStorage defines the persistent storage of each instance.
// +kubebuilder:validation:XValidation:rule="quantity(string(self.size)).compareTo(quantity(string(oldSelf.size))) >= 0",message="storage.size can only be increased"
// +kubebuilder:validation:XValidation:rule="has(self.storageClassName) == has(oldSelf.storageClassName) && (!has(self.storageClassName) || self.storageClassName == oldSelf.storageClassName)",message="storage.storageClassName is immutable"
type PostgresClusterStorage struct {
	// size is the requested size of each instance's volume. It can only grow.
	// +required
	Size resource.Quantity `json:"size"`

	// storageClassName is the StorageClass used for the volumes. Immutable.
	// +optional
	StorageClassName *string `json:"storageClassName,omitempty"`
}

// PostgresClusterPhase is a high-level summary of the cluster lifecycle.
// +kubebuilder:validation:Enum=Pending;Creating;Running;Degraded;Failed
type PostgresClusterPhase string

const (
	PostgresClusterPhasePending  PostgresClusterPhase = "Pending"
	PostgresClusterPhaseCreating PostgresClusterPhase = "Creating"
	PostgresClusterPhaseRunning  PostgresClusterPhase = "Running"
	PostgresClusterPhaseDegraded PostgresClusterPhase = "Degraded"
	PostgresClusterPhaseFailed   PostgresClusterPhase = "Failed"
)

// PostgresClusterStatus defines the observed state of PostgresCluster.
type PostgresClusterStatus struct {
	// observedGeneration is the most recent generation observed by the controller.
	// +optional
	ObservedGeneration int64 `json:"observedGeneration,omitempty"`

	// readyInstances is the number of instances that are ready.
	// +optional
	ReadyInstances int32 `json:"readyInstances,omitempty"`

	// phase is a high-level summary of the cluster state.
	// +optional
	Phase PostgresClusterPhase `json:"phase,omitempty"`

	// conditions represent the current state of the PostgresCluster resource.
	// Each condition has a unique type and reflects the status of a specific aspect of the resource.
	//
	// Standard condition types include:
	// - "Available": the resource is fully functional
	// - "Progressing": the resource is being created or updated
	// - "Degraded": the resource failed to reach or maintain its desired state
	//
	// The status of each condition is one of True, False, or Unknown.
	// +listType=map
	// +listMapKey=type
	// +optional
	Conditions []metav1.Condition `json:"conditions,omitempty"`
}

// +kubebuilder:object:root=true
// +kubebuilder:subresource:status
// +kubebuilder:resource:shortName=pgc
// +kubebuilder:printcolumn:name="Version",type=string,JSONPath=".spec.version"
// +kubebuilder:printcolumn:name="Instances",type=integer,JSONPath=".spec.instances"
// +kubebuilder:printcolumn:name="Ready",type=integer,JSONPath=".status.readyInstances"
// +kubebuilder:printcolumn:name="Phase",type=string,JSONPath=".status.phase"
// +kubebuilder:printcolumn:name="Age",type=date,JSONPath=".metadata.creationTimestamp"

// PostgresCluster is the Schema for the postgresclusters API
type PostgresCluster struct {
	metav1.TypeMeta `json:",inline"`

	// metadata is a standard object metadata
	// +optional
	metav1.ObjectMeta `json:"metadata,omitzero"`

	// spec defines the desired state of PostgresCluster
	// +required
	Spec PostgresClusterSpec `json:"spec"`

	// status defines the observed state of PostgresCluster
	// +optional
	Status PostgresClusterStatus `json:"status,omitzero"`
}

// +kubebuilder:object:root=true

// PostgresClusterList contains a list of PostgresCluster
type PostgresClusterList struct {
	metav1.TypeMeta `json:",inline"`
	metav1.ListMeta `json:"metadata,omitzero"`
	Items           []PostgresCluster `json:"items"`
}

func init() {
	SchemeBuilder.Register(func(s *runtime.Scheme) error {
		s.AddKnownTypes(SchemeGroupVersion, &PostgresCluster{}, &PostgresClusterList{})
		return nil
	})
}
