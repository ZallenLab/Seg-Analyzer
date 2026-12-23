import matplotlib.pyplot as plt

custom_discrete_colormaps = {
	
	'Custom - Discrete (3 to 8)':
	{
		3: plt.get_cmap('Set1')(0)[:3], 
		4: plt.get_cmap('Set1')(2)[:3], 
		5: plt.get_cmap('Set1')(5)[:3], 
		6: plt.get_cmap('Set1')(8)[:3], 
		7: plt.get_cmap('Set1')(1)[:3], 
		8: plt.get_cmap('Set1')(3)[:3]
	},

	'Custom - Discrete (3 to 8, orange 4)':
	{
		3: plt.get_cmap('Set1')(0)[:3],
		4: plt.get_cmap('Set1')(4)[:3],
		5: plt.get_cmap('Set1')(5)[:3],
		6: plt.get_cmap('Set1')(8)[:3],
		7: plt.get_cmap('Set1')(1)[:3],
		8: plt.get_cmap('Set1')(3)[:3]
	},

}