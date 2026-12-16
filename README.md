# sdparser: Parse Slocum glider surface dialog files

Deployed Slocum gliders periodically call into the dockserver application to report current status at each surfacing. 
The dialog from each surfacing is written to a text file and contains information such as:

- Glider name
- Current time
- GPS location
- OS errors, warnings and oddities
- Sensor values
- Current waypoint

This python package contains scripts to parse the data contained in these log files.

## Installation

Clone the repository

`git clone https://github.com/rucool/sdparser.git`

Change your current working directory to the location that you downloaded the repo

`cd sdparser`

Create conda environment from the included environment.yml file

`conda env create -f environment.yml`

Once the environment is done building, activate the environment

`conda activate sdparser`

Install the toolbox to the conda environment from the root directory of the sdparser toolbox

`pip install .`

The toolbox should now be installed to your conda environment
