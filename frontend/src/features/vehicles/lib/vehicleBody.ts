import type { VehicleBody, VehicleDetail } from '../types'

/** The editable fields of a vehicle, as the form starts from them. */
export function fromVehicle(v: VehicleDetail): VehicleBody {
  return {
    chassis_no: v.chassis_no,
    motor_no: v.motor_no,
    model: v.model,
    passenger_capacity: v.passenger_capacity,
    op_zone: v.op_zone,
    controller_no: v.controller_no,
    manufacturer_name_text: v.manufacturer_name_text,
    body_colour: v.body_colour,
    manufacture_year: v.manufacture_year,
    insurance_policy_no: v.insurance_policy_no,
    battery_type: v.battery_type,
    battery_count: v.battery_count,
  }
}
