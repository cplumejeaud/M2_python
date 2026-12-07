#!/usr/bin/python3
# -*-coding:UTF-8 -*
'''
Created on 12 october 2020, Update on 05/11/2023
@author: Christine PLUMEJEAUD-PERREAU, U.M.R 7266 LIENSs
Master 2 course : Web programming with python

Introduce Bokeh
1. Make your first Hello World using Flask templating 
2. Build a viz using dummy figures to show a graphic in the Web page using Bokeh
'''
from bokeh.embed import components
from bokeh.plotting import figure
from bokeh.resources import INLINE
from flask import Flask, render_template, request
app = Flask(__name__)
import requests
import pandas as pd

from bokeh.models import ColumnDataSource
import bokeh.palettes as bp
from bokeh.plotting import figure
from bokeh.transform import factor_cmap

import numpy as np
import pandas as pd
from bokeh.io import output_notebook, show
from bokeh.models import ColumnDataSource, HoverTool
from bokeh.plotting import figure

import math

global callpoints 

def lireData():
    """ Renvoie un dataframe à partir des données lues du fichier Excel"""

    # 1. Load the downloaded dataset (update filename & separator as needed)
    path = r"C:\Travail\Enseignement\Cours_M2_python\2026\Projet Ormuz\JE-Ormuz\data\ESCALES_GDS_TANKERS_+55000dwt.xlsx"
    df = pd.read_excel(path)

    # Replace with actual column names from your file:
    SHIP_ID = "MMSI"  # e.g., 'imo', 'mmsi', or 'ship_id'
    ARRIVAL = "Arrival Time"  # e.g., 'date_entree', 'ata', 'start_time'
    DEPARTURE = "departure_time"  # e.g., 'date_sortie', 'atd', 'end_time'
    #DEPARTURE = ARRIVAL + Hours in Port

    # Convert to datetime and sort chronologically per vessel
    df[ARRIVAL] = pd.to_datetime(df[ARRIVAL])
    #df[DEPARTURE] = pd.to_datetime(df[DEPARTURE])
    df = df.sort_values([SHIP_ID, ARRIVAL]).reset_index(drop=True)

    # Calculate duration (in days) between previous departure and next arrival #DEPARTURE
    prev_departure = df.groupby(SHIP_ID)[ARRIVAL].shift(1)
    df["between_call_days"] = (df[ARRIVAL] - prev_departure).dt.total_seconds() / (
        3600 * 24
    )

    # Filter out first calls (NaN) and any overlapping/negative AIS anomalies
    durations = df["between_call_days"].dropna()
    durations = durations[durations > 0]

    print(df.columns)
    print(df.shape)
    return df
    
@app.route('/formAmiraute')
def lire_param():
    """ Prouve que le serveur recoit bien le formulaire avec le paramètre admiralty"""
    origin = request.args.get("originePort")
    if (origin != None ) :
        print(origin)
    else : 
        #origin = 'Shanghai'
        print("choose at least one port")
    
    dest = request.args.get("destinationPort")
    if (dest != None ) :
        print(dest)
    else : 
        print("choose at least one port for destination")
    
    #Appeler la redéfinition du graphique avec ce paramètre
    return build_viz_with_param(origin)

def build_viz_with_param(param):
    """ Compute the figure to send it into the template
        msg default value is 'ma premiere visite'
        Then, msg will take the value of the param of /formAmiraute
    """

    df = lireData()
    p = plot_histogram(df,  param)

    # grab the static resources
    js_resources = INLINE.render_js()
    css_resources = INLINE.render_css()

    # render template
    script, div = components(p)
    html = render_template(
        'forms_port_ormuz.html',
        plot_script=script,
        plot_div=div,
        message='ma premiere visite',
        js_resources=js_resources,
        css_resources=css_resources,
    )
    return html

def plot_histogram(df, name_of_port = 'Shanghai'): 
    df_valid = df[df["between_call_days"] > 0].copy()
    
    print(name_of_port)
    print(df["Port"].eq(name_of_port).any())#True, là, else, it is not OK 
    #print(pd.unique(df.Port))

    if name_of_port is not None and  df["Port"].eq(name_of_port).any(): 
        print("Choosen port : ["+name_of_port+']')
        if not df["Port"].eq(name_of_port).any():
            print(f"Port introuvable : {name_of_port}")
        df_valid = df_valid[df["Port"]==name_of_port]
    
    print(f"Filtered dataframe with size {str(df_valid.shape)}")
    
    # 2. Séparation avant et après le 28/02/2026
    cutoff_date = pd.Timestamp("2026-02-28")

    ARRIVAL = "Arrival Time"
    # Adaptez '<' ou '<=' selon que vous souhaitez inclure le 28/02 dans la première période
    avant = df_valid[df_valid[ARRIVAL] < cutoff_date]["between_call_days"]
    apres = df_valid[df_valid[ARRIVAL] >= cutoff_date]["between_call_days"]

    # 3. Calcul d'intervalles (bins) communs pour une comparaison directe
    max_val = df_valid["between_call_days"].quantile(0.99)
    bins = np.linspace(0, max_val, 51)

    hist_avant, edges = np.histogram(avant, bins=bins)
    hist_apres, _ = np.histogram(apres, bins=bins)

    source_avant = ColumnDataSource(
        data={
            "top": hist_avant,
            "left": edges[:-1],
            "right": edges[1:],
        }
    )

    source_apres = ColumnDataSource(
        data={
            "top": hist_apres,
            "left": edges[:-1],
            "right": edges[1:],
        }
    )

    # 4. Création du graphique Bokeh superposé
    p = figure(
        title="Durée entre escales : Avant vs Après le 28/02/2026",
        x_axis_label="Durée entre escales (Jours)",
        y_axis_label="Nombre de trajets",
        width=900,
        height=450,
        tools="pan,wheel_zoom,box_zoom,reset,save",
    )

    # Distribution AVANT le 28/02/2026 (Vert)
    r_avant = p.quad(
        top="top",
        bottom=0,
        left="left",
        right="right",
        source=source_avant,
        fill_color="#2ca02c",
        line_color="white",
        alpha=0.5,
        legend_label=f"Avant le 28/02/2026 (n={len(avant)})",
    )

    # Distribution APRÈS le 28/02/2026 (Rouge)
    r_apres = p.quad(
        top="top",
        bottom=0,
        left="left",
        right="right",
        source=source_apres,
        fill_color="#d62728",
        line_color="white",
        alpha=0.5,
        legend_label=f"Après le 28/02/2026 (n={len(apres)})",
    )

    # Configuration de la légende interactive (cliquer masque/affiche une série)
    p.legend.location = "top_right"
    p.legend.click_policy = "hide"

    # Infobulles au survol
    p.add_tools(
        HoverTool(
            renderers=[r_avant],
            tooltips=[
                ("Période", "Avant le 28/02/2026"),
                ("Durée (jours)", "@left{0.1f} – @right{0.1f}"),
                ("Nombre", "@top"),
            ],
        )
    )
    p.add_tools(
        HoverTool(
            renderers=[r_apres],
            tooltips=[
                ("Période", "Après le 28/02/2026"),
                ("Durée (jours)", "@left{0.1f} – @right{0.1f}"),
                ("Nombre", "@top"),
            ],
        )
    )

    return p

    #output_notebook()
    #show(p)


if __name__ == '__main__':
    callpoints = lireData() #Executed when for server init, never after
    
    app.run(debug=True, port=5050)