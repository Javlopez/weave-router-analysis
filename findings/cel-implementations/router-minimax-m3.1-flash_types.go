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
//
// The rules below live on the spec object so that they can also see fields
// that were absent in the previous version of the object. A rule attached to
// an optional field is only evaluated when that field is present in the new
// object, and `oldSelf` of an absent field evaluates to its default value.
// Moving the rules up to the spec level lets them compare the whole object
// and catch every change.
//
// +kubebuilder:validation:XValidation:rule="self.version == oldSelf.version",message="version is immutable"
// +kubebuilder:validation:XValidation:rule="has(self.storage.storageClassName) == has(oldSelf.storage.storageClassName) && (!has(self.storage.storageClassName) || self.storage.storageClassName == oldSelf.storage.storageClassName)",message="storage.storageClassName is immutable"
type PostgresClusterSpec struct {
	// version is the major PostgreSQL version to run.
	// It can only be set at creation time: changing it would require a
	// major version upgrade, which the operator does not perform.
	// +kubebuilder:validation:Required
	// +kubebuilder:validation:Enum="16";"17"
	Version string `json:"version"`

	// instances is the number of PostgreSQL instances in the cluster.
	// +kubebuilder:validation:Minimum=1
	// +kubebuilder:validation:Maximum=5
	// +kubebuilder:default=1
	// +optional
	Instances int32 `json:"instances,omitempty"`

	// storage describes the persistent volume provisioned for each instance.
	// +kubebuilder:validation:Required
	Storage PostgresStorageSpec `json:"storage"`
}

// PostgresStorageSpec describes the storage of a PostgresCluster instance.
type PostgresStorageSpec struct {
	// size is the requested size of the persistent volume for each instance.
	// The size can only grow: shrinking a volume is not supported by most
	// storage backends and would require data migration.
	// +kubebuilder:validation:Required
	// +kubebuilder:validation:XValidation:rule="quantity(string(self)).compareTo(quantity(string(oldSelf))) >= 0",message="storage.size can only grow"
	Size resource.Quantity `json:"size"`

	// storageClassName is the StorageClass used to provision the volumes.
	// It is immutable: changing it would orphan the existing volumes.
	// +optional
	StorageClassName string `json:"storageClassName,omitempty"`
}

// PostgresClusterStatus defines the observed state of PostgresCluster.
type PostgresClusterStatus struct {
	// INSERT ADDITIONAL STATUS FIELD - define observed state of cluster
	// Important: Run "make" to regenerate code after modifying this file

	// For Kubernetes API conventions, see:
	// https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md#typical-status-properties

	// observedGeneration is the most recent generation observed by the
	// controller. It is used to detect stale status.
	// +optional
	ObservedGeneration int64 `json:"observedGeneration,omitempty"`

	// readyInstances is the number of instances that are currently ready
	// to serve traffic.
	// +optional
	ReadyInstances int32 `json:"readyInstances,omitempty"`

	// phase is the current lifecycle phase of the cluster.
	// +kubebuilder:validation:Enum=Pending;Creating;Running;Degraded;Failed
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

// PostgresClusterPhase is the lifecycle phase of a PostgresCluster.
type PostgresClusterPhase string

const (
	// PostgresClusterPhasePending means the cluster has been accepted but
	// no resources have been created yet.
	PostgresClusterPhasePending PostgresClusterPhase = "Pending"
	// PostgresClusterPhaseCreating means the underlying resources are being created.
	PostgresClusterPhaseCreating PostgresClusterPhase = "Creating"
	// PostgresClusterPhaseRunning means all the requested instances are ready.
	PostgresClusterPhaseRunning PostgresClusterPhase = "Running"
	// PostgresClusterPhaseDegraded means the cluster is running but some
	// instances are not ready.
	PostgresClusterPhaseDegraded PostgresClusterPhase = "Degraded"
	// PostgresClusterPhaseFailed means the cluster could not be provisioned.
	PostgresClusterPhaseFailed PostgresClusterPhase = "Failed"
)

// +kubebuilder:object:root=true
// +kubebuilder:subresource:status
// +kubebuilder:resource:path=postgresclusters,singular=postgrescluster,shortName=pgc,scope=Namespaced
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
