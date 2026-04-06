# Intelligent MQ Topology Simplification

## 1. Problem Description

Enterprise IBM MQ environments have evolved over long periods of time to support mission-critical messaging. As new applications were onboarded and legacy systems were extended, MQ topologies organically grew into dense, highly interconnected networks.

These environments now commonly exhibit excessive queue manager sprawl, complex routing paths, and tightly coupled application dependencies, making them difficult to operate, secure, and modernize.

- Applications connect to multiple queue managers to access required queues  
- Large numbers of point-to-point channels with unclear ownership  
- Operational risk due to brittle routing and lack of standardization  
- Slow onboarding and high manual effort for provisioning and change  

---

## 2. Hackathon Mission

The goal of this hackathon is to rethink how MQ environments are designed and managed by combining automation with intelligent reasoning. Teams will demonstrate how legacy MQ topologies can be transformed into simplified, standardized, and future-ready architectures that support scale and change.

- Apply intelligence to analyze and reason about existing MQ deployments  
- Produce a defensible and explainable target-state architecture  
- The target state will be used to drive automation-first provisioning of MQ infrastructure  

---

## 3. Inputs

Participants will be provided with CSV datasets representing the current (as-is) MQ environment. These datasets are the authoritative source for analysis and transformation. Teams should not assume any additional information beyond what is explicitly supplied in the input data.

- Queue managers and their identifiers  
- Queues and owning queue managers  
- Inter-manager channels and connectivity  
- Applications and producer / consumer relationships  
- Optional metadata such as neighborhoods or regions  

---

## 4. Core Constraints

The following constraints must be strictly enforced in the target-state design. Solutions that violate these constraints are considered invalid. These constraints represent enterprise standards intended to reduce risk, improve clarity, and enable automation.

- Exactly one queue manager per application (1 QM per AppID). Applications connect only to their own queue manager.  
- Data Producers write to a Local Queue with the remote queue attribute on (referred to as a `remoteQ`) within their own Queue Manager. The `remoteQ` leverages a transmission queue (referred to as an `xmitq`) to send messages via server channels to another queue manager.  
- Queue managers communicate via sender/receiver channels. Channels have deterministic naming pairs (`fromQM.toQM` / `toQM.fromQM`).  
- Channels do not exist in the input data; teams should judiciously introduce channels for interconnecting Queue Managers.  
- Consumers read from local queues. These local queues receive data from their channel.  

---

## 5. Topology Simplification Goals

A primary objective of the hackathon is measurable reduction in MQ topology complexity. Teams must demonstrate that their proposed target state is meaningfully simpler than the as-is environment while remaining robust and scalable.

Opportunities for simplification:

- Reduce the total number of channels and routing hops without reducing application capabilities  
- Eliminate redundant or unused MQ objects  
- Avoid cycles and excessive fan-in / fan-out patterns  
- Define and apply a quantitative complexity metric  

---

## 6. Target State Definition

The target state should represent a clean, well-structured MQ architecture that satisfies all constraints and enables automation of provisioning. Designs should reflect production-grade standards and be suitable for real enterprise deployment.

- Clear ownership of queue managers and queues  
- Predictable and deterministic message routing  
- Secure-by-default configuration  
- Output expressed as CSV, suitable for automation  

---

## 7. Intelligent MQ Inventory & Target-State Agent

Teams are encouraged to conceptualize an intelligent agent that understands the MQ environment and assists with transformation decisions. The agent should support both autonomous analysis and human-in-the-loop validation.

- Discover existing queue managers, queues, and channels  
- Identify producer and consumer relationships  
- Surface anomalies such as unused or redundant objects  
- Explain why specific target-state decisions were made  

---

## 8. Expected Deliverables

Each team must submit a complete and coherent set of deliverables that demonstrate both technical correctness and clarity of thinking.

- A target-state topology dataset in CSV format identical to the input CSV structure  
- As-is vs target complexity analysis (including algorithm and computed metrics)  
- Topology visualizations demonstrating the ideal topology  
- Design and decision documentation  

---

## 9. Success Criteria

Successful solutions will balance simplicity, rigor, and enterprise realism. Judging will focus on the quality of reasoning as much as the final output.

- All constraints correctly enforced  
- Clear and explainable design decisions  
- Demonstrated reduction in complexity  
- Applicability to real enterprise MQ environments  

---

## 10. MQ 101

Below information is intended as a primer into the world of IBM MQ. While in-depth MQ knowledge is not required for solving this problem, a general overview will help in understanding the terminology and constraints.

- There is a course on Develop You, which is a beginner-friendly introduction to MQ: *IBM MQ - Introduction to IBM MQ*  
- We encourage you to consult AI tools like Microsoft Copilot / GitHub Copilot for clarifications on IBM MQ  