#!/usr/bin/env python3
# Styling: PEP 8

"""KXR file for handling sensors/transducers connected to the KXR ADS1256 Pi hat"""

#TODO change tare to be in ram and have a zero value that is set in the config file

from ADC import ADS1256
import numpy as np
import yaml

from datetime import datetime
from pytz import timezone
est = timezone('US/Eastern')

def print_log(message:str):
    lines = message.split('\n')
    for line in lines:
        print(f"[{datetime.now(tz=est).strftime('%Y-%m-%d %H:%M:%S')}] {line}")

import os
module_path = os.path.abspath(__file__)
module_directory = os.path.dirname(module_path)
del os


class DAQ:

    def __init__(self, config_filename: str):
        self.config_filename = config_filename

        self.config = {}
        self.enabled_adc_ids = []
        self.adcs = {}

        self.sensor_names = []
        self.sensors = {}
        self.sensors_by_adc = {}

        self.load_ADC_from_config()
        self.load_sensors_from_config()

    def load_ADC_from_config(self):
        if not self.config:
            with open(self.config_filename, 'r') as file:
                self.config = yaml.safe_load(file)

        # load ADCs
        ADC1_ENABLED = self.config["ADC1"]["enabled"]
        ADC2_ENABLED = self.config["ADC2"]["enabled"]
            
        if not (ADC1_ENABLED or ADC2_ENABLED):
            print_log("---No ADC Enabled---")
            exit()

        if ADC1_ENABLED:
            self.enabled_adc_ids.append(1)
        if ADC2_ENABLED:
            self.enabled_adc_ids.append(2)

        # sets and initilizes the enabled ADCs from the config file
        for adc_id in self.enabled_adc_ids:
            rst_pin = self.config[f"ADC{adc_id}"]["RST_PIN"]
            cs_pin = self.config[f"ADC{adc_id}"]["CS_PIN"]
            drdy_pin = self.config[f"ADC{adc_id}"]["DRDY_PIN"]

            self.adcs[adc_id] = ADS1256.ADS1256(rst_pin, cs_pin, drdy_pin)
            self.init_adc(adc_id)

            print_log(f"ADC{adc_id} Initialized")

    def init_adc(self, adc_id: int):
        adc = self.adcs[adc_id]
        gain = self.config[f"ADC{adc_id}"]["gain"]
        data_rate = self.config[f"ADC{adc_id}"]["data_rate"]
        buffer = self.config[f"ADC{adc_id}"].get("buffer", False)

        adc.init()
        adc.configADC(ADS1256.GAIN_E[gain], ADS1256.DRATE_E[data_rate], buffer)
        if not self.config[f"ADC{adc_id}"]["differential"]:
            adc.setMode(0)


    def create_sensor(self, sensor_name: str):
        """Factory method to create a sensor tied to this DAQ's config."""
        return Sensor(sensor_name, self)
    
    def load_sensors_from_config(self):
        if not self.config:
            with open(self.config_filename, 'r') as file:
                self.config = yaml.safe_load(file)

        for sensor_name in self.config["sensors"]:
            sensor_name = str(sensor_name)

            self.sensor_names.append(sensor_name)
            self.sensors[sensor_name] = self.create_sensor(sensor_name)

        self.sensors_by_adc = {adc_id: [] for adc_id in self.enabled_adc_ids}
        for sensor in self.sensors.values():
            if hasattr(sensor, 'adc_id'):
                self.sensors_by_adc[sensor.adc_id].append(sensor)
        for sensors in self.sensors_by_adc.values():
            sensors.sort(key=lambda s: s.channel_id)

    def get_sensor_names(self) -> list:
        return self.sensor_names       

    def get_sensor_dict(self) -> dict:
        return self.sensors

    def get_all_sensor_values(self, cal:bool=True) -> dict:
        """
        Fetches and applies calibration to all configured sensors.
        
        Returns:
            dict: {sensor_name: calibrated_value}. A sensor whose ADC timed out is left out of the result
        """
        sensor_values = {}
        pending = {adc_id: list(sensors) for adc_id, sensors in self.sensors_by_adc.items()}
        while any(pending.values()):
            # one channel per ADC per round
            batch = [(adc_id, sensors.pop(0)) for adc_id, sensors in pending.items() if sensors]
            for adc_id, sensor in batch:
                self.adcs[adc_id].startConversion(sensor.channel_id)
            for adc_id, sensor in batch:
                try:
                    voltage = self.adcs[adc_id].readConversionVoltage()
                except TimeoutError as e:
                    print_log(f"{sensor.name}: {e}")
                    continue
                if cal:
                    sensor_values[sensor.name] = sensor.apply_calibration(voltage)
                else:
                    sensor_values[sensor.name + "_raw"] = voltage
        return sensor_values


    def check_health(self, retries: int = 1) -> bool:
        """Checks if the connected ADCs are responding properly, and attempts to reconnect if not."""
        all_healthy = True
        for adc_id, adc in self.adcs.items():
            chip_id = adc.readChipID()
            if chip_id == 3:
                print_log(f"Health Check: ADC{adc_id} is connected and responding.")
            else:
                print_log(f"Health Check: ADC{adc_id} failed! Chip ID returned {chip_id} (expected 3).")
                
                reconnected = False
                for attempt in range(retries):
                    print_log(f"Attempting to reconnect ADC{adc_id} (Attempt {attempt + 1}/{retries})...")
                    
                    try:
                        self.init_adc(adc_id)
                    except TimeoutError as e:
                        print_log(f"ADC{adc_id} reinit failed: {e}")
                        continue
                    
                    if adc.readChipID() == 3:
                        print_log(f"ADC{adc_id} reconnected successfully.")
                        reconnected = True
                        break
                
                if not reconnected:
                    print_log(f"ADC{adc_id} reconnection failed.")
                    all_healthy = False
        return all_healthy

    def cleanup(self):
        for adc in self.adcs.values():
            adc.module_exit()
    
    def __enter__(self):
        # Verify ADCs are connected, with 3 reconnection attempts
        if not self.check_health(retries=3):
            self.cleanup()
            raise SystemExit("CRITICAL: ADCs failed health check. Aborting startup.")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()


class Sensor:
    """Sensor parent class which maps the sensor to the ADC and its channel"""
    sensor_type = None

    def __init__(self, sensor_name: str, daq: DAQ):
        """Sets ADC and channel of sensor
        
        Args:
            sensor_name (str): name of sensor in config file
            daq (DAQ): The DAQ manager instance
        """
        self.name = sensor_name
        self.daq = daq
        
        sensor_found = False
        # check for sensors on each enabled ADC
        for adc_id in self.daq.enabled_adc_ids:
            if sensor_found:
                break
            # check each channel of the adc
            for channel_id in self.daq.config[f"ADC{adc_id}"]["channels"]:
                if sensor_found:
                    break

                attached_device_name = self.daq.config[f"ADC{adc_id}"]["channels"][channel_id]
                
                # print_log(f"{attached_device_name}\t{sensor_name}")


                # filter for sensors of sensor type and create a list of them
                if attached_device_name == sensor_name:
                    self.adc_id = adc_id
                    self.channel_id = channel_id
                    sensor_found = True

        if not sensor_found:
            print_log(f"Error: No Sensor with name: {sensor_name} found --> Check config file")
            return
            # might raise some exception here

        cfg = self.daq.config["sensors"][sensor_name]
        coeffs = cfg.get("coeffs")
        if coeffs is None:
            zero = cfg.get("zero") or 0
            scale = cfg.get("scale") or 1
            coeffs = [zero, scale, 0]
            print_log(f"Warning: no coeffs for <{self.name}>, using linear zero/scale")
        if len(coeffs) != 3:
            raise ValueError(f"<{self.name}> coeffs must have 3 values [a0, a1, a2]")
        
        self.a0, self.a1, self.a2 = coeffs

    def get_voltage(self) -> float:
        """Gets the voltages of a sensor
        
        Returns:
            sensor_voltage (float): the voltage (0-5V) returned from the sensor
        """
        adc = self.daq.adcs[self.adc_id]
        sensor_voltage = adc.getChannelVoltage(self.channel_id) # gets the sensor voltage
        return sensor_voltage

    def apply_calibration(self, voltage: float) -> float:
        """Applies calibration to a voltage reading
        
        Args:
            voltage (float): the voltage reading from the sensor
        
        Returns:
            cal_value (float): the calibrated value from the sensor
        """
        cal_value = self.a0 + self.a1 * voltage + self.a2 * voltage**2
        return cal_value
    
    def get_calibrated_value(self):
        """Gets the calibrated value using the coefficients from the config file in second order polynomial form

        Returns:
            cal_value (float): the calibrated value from the sensor
        """
        return self.apply_calibration(self.get_voltage())
    
    # def get_calibrated_value_linear(self):
    #    """Gets the calibrated value using the zero and scale from the config file

    #    Returns:
    #        cal_value (float): the calibrated value from the sensor
    #    """
    #    return self.apply_calibration(self.get_voltage())

    # def calibrate_tare(self, num_samples: int):
    #     """Calibrates the tare of the load cell from several samples
        
    #     Args:
    #         num_samples (int): number of samples to average for the tare
    #     """
    #     sample_arr = np.array([])
    #     print_log(f"Load Cell <{self.name}> Calibrating Tare")
    #     self.tare = 0
    #     for i in range(num_samples):
    #         sample_arr = np.append(sample_arr, self.get_force())
    #     self.set_tare(-1 * np.mean(sample_arr))
    #     print_log(f"Load Cell <{self.name}> Tare Calibrated")
