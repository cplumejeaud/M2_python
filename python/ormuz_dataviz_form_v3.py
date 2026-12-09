#!/usr/bin/python3
# -*-coding:UTF-8 -*
'''
Created on 12 october 2020, Update on 05/11/2023
@author: Christine PLUMEJEAUD-PERREAU, U.M.R 7266 LIENSs
Master 2 course : Web programming with python

Introduce Bokeh
1. Make your first Hello World using Flask templating 
2. Build a viz using dummy figures to show a graphic in the Web page using Bokeh
3. put a form to choose the name of the port for which the graphic is done
4. Add a map also
5. put a form to choose the name of the port for which tha map is centered on
6. change the form to choose the name of the country for which the graphic is done
7. the form is now with ajax inside : each select change the content of the plot, not the map

Using templates forms_port_ormuz_v3.html update_map.html update_graphic.html

'''

from bokeh.embed import components
from bokeh.plotting import figure
from bokeh.resources import INLINE
from flask import Flask, render_template, request, jsonify
app = Flask(__name__)
import requests

from bokeh.models import ColumnDataSource, HoverTool
import bokeh.palettes as bp
from bokeh.plotting import figure
from bokeh.transform import factor_cmap
from bokeh.io import output_notebook, show

import numpy as np
import pandas as pd
import geopandas as gpd
from datetime import datetime, timedelta

import folium
from folium.plugins import MarkerCluster

import math
import os

global callpoints 
global ports
global DATAPATH

def lireData():
    """ Renvoie un dataframe à partir des données lues du fichier Excel"""

    # 1. Load the downloaded dataset (update filename & separator as needed)
    path = r"C:\Travail\Enseignement\Cours_M2_python\2026\Projet Ormuz\JE-Ormuz\data\ESCALES_GDS_TANKERS_+55000dwt.xlsx"
    df = pd.read_excel(path)

    # Replace with actual column names from your file:
    SHIP_ID = "MMSI"  # e.g., 'imo', 'mmsi', or 'ship_id'
    ARRIVAL = "Arrival Time"  # e.g., 'date_entree', 'ata', 'start_time'
    DEPARTURE = "departure_time"  # e.g., 'date_sortie', 'atd', 'end_time'

    # Convert to datetime and sort chronologically per vessel
    df[ARRIVAL] = pd.to_datetime(df[ARRIVAL])
    df[DEPARTURE] = pd.to_datetime(df[ARRIVAL])+ pd.to_timedelta(df['Hours in Port'], unit='h')
    
    df = df.sort_values([SHIP_ID, ARRIVAL]).reset_index(drop=True)

    # Calculate duration (in days) between previous departure and next arrival #DEPARTURE
    prev_departure = df.groupby(SHIP_ID)[DEPARTURE].shift(1)
    df["between_call_days"] = (df[ARRIVAL] - prev_departure).dt.total_seconds() / (
        3600 * 24
    )

    # Filter out first calls (NaN) and any overlapping/negative AIS anomalies
    durations = df["between_call_days"].dropna()
    durations = durations[durations > 0]
    df = df[df["between_call_days"] > 0]
    print(df.columns)
    print(df.shape)
    return df
    
def create_ports_listoptions() :
    list_toselect = pd.unique(callpoints.Port)
    
    liste_options = list()
    option_str = '<option value="%s">%s</option>'
    for items in list_toselect:
        test = option_str %(items, items)
        liste_options.append(test)
    return liste_options        

def plot_histogram(name_of_country): 
    df_valid = callpoints.copy()
    
    print(name_of_country)
    print(callpoints["Country"].eq(name_of_country).any())#True, là, else, it is not OK 
    #print(pd.unique(callpoints.Port))

    if name_of_country is not None and  callpoints["Country"].eq(name_of_country).any(): 
        print("Choosen Country : ["+name_of_country+']')
        if not callpoints["Country"].eq(name_of_country).any():
            print(f"Country introuvable : {name_of_country}")
        df_valid = df_valid[callpoints["Country"]==name_of_country]
    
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

def create_amap(param):
    ports_filt = ports
    zoom_level = 7
    center = dict()
    center['lat'] = ports_filt['LatitudeDecimal'].mean()
    center['long'] = ports_filt['LongitudeDecimal'].mean()
    
    if param != None:
        # Centrer la carte sur le port sélectionné
        res = ports.query("PortName.str.contains('{0}', case=False, na=False)".format(param), engine="python") 
        if not res.empty: 
            print("Found a port with this name to center on")
            center['lat'] = float(res['LatitudeDecimal'].iloc[0])
            center['long'] = float(res['LongitudeDecimal'].iloc[0])
            zoom_level = 10
        else:
            # Valeurs par défaut si aucun port n'est trouvé (évite l'erreur IndexError)
            center['lat'] = 49.49437
            center['long'] = 0.107929 

    # Centrer la carte
    m = folium.Map(location=(center['lat'] , center['long']), zoom_start=zoom_level, width=1200, height=800)

    ## add markers for ports
    group_1 = folium.FeatureGroup("ports").add_to(m)
    #PortID	PortName	Country	LatitudeDecimal	LongitudeDecimal	InsideOrmuz	geometry	ADMIN	REGION_UN	SUBREGION	
    popup_content = '<table><tr><td>PortName</td><td>{0}</td></tr><tr><td>Country</td><td>{1}</td></tr><tr><td>REGION_UN</td><td>{2}</td></tr><tr><td>SUBREGION</td><td>{3}</td></tr></table>'

    for index, row in ports_filt.iterrows() :
        #position des markers  : [latitude, longitude]
        iconColor = 'green'
        if row.InsideOrmuz is not None or row.InsideOrmuz=='True' : 
            iconColor = 'black'
        if param is not None and row.PortName.casefold() == param.casefold():
            iconColor = 'red'
        folium.Marker(
            location=[row.LatitudeDecimal, row.LongitudeDecimal], 
            tooltip=row.PortName,
            popup=popup_content.format(row.PortName, row.Country, row.REGION_UN, row.SUBREGION),
            icon=folium.Icon(color=iconColor),
        ).add_to(group_1)
    
    folium.LayerControl().add_to(m)
    
    # bounds = [[ports_filt['LatitudeDecimal'].min(), ports_filt['LongitudeDecimal'].min()], 
    #           [ports_filt['LatitudeDecimal'].max(), ports_filt['LongitudeDecimal'].max()]]
    # m.fit_bounds(bounds)
    return m

@app.route('/formCountry')
def lire_param_country():
    """ Prouve que le serveur recoit bien le formulaire avec le paramètre admiralty"""
    origin = request.args.get("country")
    if (origin != None ) :
        print(origin)
    else : 
        print("choose at least one country for origin")
    
        
    #Appeler la redéfinition du graphique avec ce paramètre
    """ Compute the figure to send it into the template
        msg default value is 'ma premiere visite'
        Then, msg will take the value of the param of /formCountry
    """

    p = plot_histogram(origin)
    m = create_amap(origin)
    
    ## Compute a liste of ports to choose
    liste_ports = create_ports_listoptions()

    # grab the static resources
    js_resources = INLINE.render_js()
    css_resources = INLINE.render_css()

    # render template
    script, div = components(p)
    html = render_template(
        'forms_port_ormuz_v3.html',
        plot_script=script,
        plot_div=div,
        message='It is the version 3 (forms_port_ormuz_v3)'+(origin or 'INCONNU'),
        js_resources=js_resources,
        css_resources=css_resources,
        liste_ports = ' '.join(liste_ports),
        msg = m.get_root()._repr_html_()
    )
    return html

@app.route('/formPorts')
def lire_param():
    """ Prouve que le serveur recoit bien le formulaire avec le paramètre originePort"""
    origin = request.args.get("originePort")
    if (origin != None ) :
        print(origin)
    else : 
        #origin = 'Shanghai'
        print("choose at least one port for origin")
    
    dest = request.args.get("destinationPort")
    if (dest != None ) :
        print(dest) #the default value that is displayed
    else : 
        print("choose at least one port for destination")
    
    #Appeler la redéfinition du graphique avec ce paramètre
    p = plot_histogram(origin)
    m = create_amap(origin)
    
    ## Compute a liste of ports to choose
    liste_ports = create_ports_listoptions()

    # grab the static resources
    js_resources = INLINE.render_js()
    css_resources = INLINE.render_css()

    # render template
    script, div = components(p)
    html = render_template(
        'forms_port_ormuz_v3.html',
        plot_script=script,
        plot_div=div,
        message='visite on forms_port_ormuz_v3 with '+(origin or 'INCONNU'),
        js_resources=js_resources,
        css_resources=css_resources,
        liste_ports = ' '.join(liste_ports),
        msg = m.get_root()._repr_html_()
    )
    return html


@app.route('/updatemap', methods=['GET','POST'])
def update_map_ajax():
    portname = request.args.get("originePort")
    print("parametre lu")
    print(portname)
        
    m = create_amap(portname)
    
    # pass the msg (the map) to render_template    
    return jsonify(
        html_plot=render_template('update_map.html', msg=m.get_root()._repr_html_())
    )


@app.route('/update_graphic', methods=['GET','POST'])
def update_graphic_map():
    #Parse the param
    param = request.args.get("country")
    print("We update_graphic with "+param)
    #Appeler la redéfinition du graphique avec ce paramètre
    fig = plot_histogram(param)
    
    # render template
    script, div = components(fig)

    # pass the div and script to render_template    
    return jsonify(
        html_plot=render_template('update_figure.html', plot_script=script, plot_div=div)
    )
    
if __name__ == '__main__':
    DATAPATH = r"C:\Travail\Enseignement\Cours_M2_python\2026\Projet Ormuz\JE-Ormuz\data"
    callpoints = lireData() #Executed when for server init, never after
    
    ## Add Country column to callpoints
    callpoints['Port_upper'] = callpoints['Port'].str.strip().str.upper()
    ports = gpd.read_file(os.path.join(DATAPATH,'ormuz_geoworld_ports_continents_4326.gpkg'))
    callpoints = callpoints.join(ports[['PortName', 'Country']].set_index('PortName'), on='Port_upper')

    app.run(debug=True, port=5050)