#pragma once

#include <sc-memory/sc_keynodes.hpp>

class PersonnelKeynodes : public ScKeynodes
{
public:
    static inline ScKeynode const action_search_department_executors_cpp{
        "action_search_department_executors_cpp", ScType::ConstNodeClass};

    static inline ScKeynode const concept_department{
        "concept_department", ScType::ConstNodeClass};
    static inline ScKeynode const concept_position{
        "concept_position", ScType::ConstNodeClass};
    static inline ScKeynode const concept_employee{
        "concept_employee", ScType::ConstNodeClass};
    static inline ScKeynode const concept_staff_employee{
        "concept_staff_employee", ScType::ConstNodeClass};

    static inline ScKeynode const nrel_works_in{
        "nrel_works_in", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_holds_position{
        "nrel_holds_position", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_is_head_of{
        "nrel_is_head_of", ScType::ConstNodeNonRole};
    static inline ScKeynode const nrel_has_supervisor{
        "nrel_has_supervisor", ScType::ConstNodeNonRole};

    static inline ScKeynode const nrel_result{
        "nrel_result", ScType::ConstNodeNonRole};
};
